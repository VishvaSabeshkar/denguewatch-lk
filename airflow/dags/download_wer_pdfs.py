import re
import time
from pathlib import Path
from urllib.parse import urljoin

import pendulum
import requests
from airflow.sdk import Param, dag, get_current_context, task
from airflow.providers.postgres.hooks.postgres import PostgresHook

from denguewatch_lib.assets import WER_PDFS
from denguewatch_lib.wer_parser import FIRST_WER_YEAR

CONN_ID = "dengue_db"
TZ = "Asia/Colombo"
LIST_URL = "https://www.epid.gov.lk/weekly-epidemiological-report/weekly-epidemiological-report"
PDF_DIR = Path("/opt/airflow/wer_pdfs")

# Honest identification: who we are and how to reach us
CONTACT = "https://github.com/VishvaSabeshkar/denguewatch-lk"
HEADERS = {
    "User-Agent": f"DengueWatchLK/1.0 (non-commercial public-health portfolio project; contact: {CONTACT})"
}

# Matches links like ..._Vol_53_no_05-english.pdf (both link styles)
LINK_RE = re.compile(
    r'href="([^"]*?Vol_(\d+)_no_(\d+)[^"]*?\.pdf)"', re.IGNORECASE)

# Responses that mean "the site is down or refusing for now", not "our code is wrong"
UNAVAILABLE_STATUS = {403, 429, 500, 502, 503, 504, 508, 509}
# seconds: try now, then after 1 min, then after 3 more
WAIT_BEFORE_ATTEMPT = [0, 60, 180]

CREATE_TABLE_SQL = """
    CREATE SCHEMA IF NOT EXISTS raw;
    CREATE TABLE IF NOT EXISTS raw.wer_files (
        year           INT         NOT NULL,
        volume         INT         NOT NULL,
        number         INT         NOT NULL,   -- report number within the year
        url            TEXT        NOT NULL,
        file_path      TEXT        NOT NULL,
        size_bytes     INT,
        downloaded_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
        PRIMARY KEY (year, number)
    );
    -- One row per visit to the source website (for freshness monitoring)
    CREATE TABLE IF NOT EXISTS raw.source_checks (
        checked_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
        source         TEXT        NOT NULL,
        http_status    INT,
        available      BOOLEAN     NOT NULL,
        reports_found  INT,
        note           TEXT
    );
"""


def years_to_check(requested, today) -> list[int]:
    """
    The year asked for in the trigger form, or this year and last year.
    Last year is included because its final reports can appear (or the site can come back)
    after New Year. Years before FIRST_WER_YEAR come from the historical dataset.
    """
    if requested:
        return [requested]
    return [year for year in (today.year - 1, today.year) if year >= FIRST_WER_YEAR]


def match_reports(html: str, years: list[int]) -> list[dict]:
    """English report links on the list page for these years, oldest first."""
    year_of_volume = {year - 1973: year for year in years}  # Vol 53 = 2026
    found = {}
    for href, vol, num in LINK_RE.findall(html):
        year = year_of_volume.get(int(vol))
        if year is None or "english" not in href.lower():
            continue  # other years, or Sinhala/Tamil versions
        # first link per report wins
        found.setdefault((year, int(num)), urljoin(LIST_URL, href))
    return [
        {"year": year, "volume": year - 1973, "number": number, "url": url}
        for (year, number), url in sorted(found.items())
    ]


def record_check(http_status, available: bool, reports_found, note: str) -> None:
    PostgresHook(postgres_conn_id=CONN_ID).run(
        """INSERT INTO raw.source_checks (source, http_status, available, reports_found, note)
           VALUES (%s, %s, %s, %s, %s);""",
        parameters=("epid_wer", http_status, available, reports_found, note),
    )


def fetch_list_page():
    """Try the list page up to 3 times. Returns (response or None, last HTTP status, note)."""
    last_status, note = None, ""
    for attempt, wait in enumerate(WAIT_BEFORE_ATTEMPT, start=1):
        if wait:
            time.sleep(wait)
        try:
            resp = requests.get(LIST_URL, headers=HEADERS, timeout=60)
        except requests.RequestException as err:
            last_status, note = None, f"could not reach the site ({type(err).__name__})"
            print(f"Attempt {attempt}: {note}")
            continue

        last_status = resp.status_code
        if resp.status_code in UNAVAILABLE_STATUS:
            note = f"site unavailable (HTTP {resp.status_code})"
            print(f"Attempt {attempt}: {note}")
            continue
        if "bandwidth limit exceeded" in resp.text.lower():
            note = "site unavailable (bandwidth limit exceeded)"
            print(f"Attempt {attempt}: {note}")
            continue

        resp.raise_for_status()  # anything else unexpected (e.g. 404) fails loudly
        return resp, last_status, "ok"
    return None, last_status, note


@dag(
    dag_id="download_wer_pdfs",
    # every day at 08:00: cheap (one page visit) and catches up quickly after an outage
    schedule="0 8 * * *",
    start_date=pendulum.datetime(2026, 11, 1, tz=TZ),
    catchup=False,
    max_active_runs=1,
    tags=["denguewatch", "ingest", "dengue"],
    params={"year": Param(None, type=[
                          "null", "integer"], description="Year to fetch. Empty = this year and last year")},
)
def download_wer_pdfs():

    @task
    def create_table():
        PostgresHook(postgres_conn_id=CONN_ID).run(CREATE_TABLE_SQL)

    @task
    def find_reports() -> list[dict]:
        """Read the list page and collect English PDF links for the years we need.
        Site down  -> log it and return nothing (run stays green, nothing is downloaded).
        Site up but no links -> fail loudly (the website has probably changed)."""
        requested = get_current_context()["params"]["year"]
        years = years_to_check(requested, pendulum.now(TZ))

        resp, status, note = fetch_list_page()
        if resp is None:
            record_check(status, False, None, note)
            print(f"WARNING: {note} after {len(WAIT_BEFORE_ATTEMPT)} attempts. "
                  "Skipping today; tomorrow's run will try again.")
            return []

        reports = match_reports(resp.text, years)
        record_check(status, True, len(reports),
                     "ok" if reports else "no report links found")
        if not reports:
            raise ValueError(
                f"No English PDFs found on the page for {years}. Has the website changed?")
        for year in years:
            # A new year has no reports for the first days: that is normal, not an error
            numbers = [r["number"] for r in reports if r["year"] == year]
            print(f"Found {len(numbers)} reports for {year} (Vol {year - 1973}): numbers {numbers}")
        return reports

    @task
    def pick_new(reports: list[dict]) -> list[dict]:
        """Keep only reports we haven't downloaded yet (idempotent)."""
        if not reports:
            return []
        have = {(year, number) for year, number in PostgresHook(postgres_conn_id=CONN_ID).get_records(
            "SELECT year, number FROM raw.wer_files;"
        )}
        new = [r for r in reports if (r["year"], r["number"]) not in have]
        labels = [f"{r['year']} No {r['number']:02d}" for r in new]
        print(f"Already have {len(reports) - len(new)}, new to download: {labels}")
        return new

    @task(
        retries=3,
        retry_delay=pendulum.duration(minutes=5),
        max_active_tis_per_dag=2,          # gentle on a government website 🙏
        map_index_template="{{ report_label }}",
        outlets=[WER_PDFS],
    )
    def download(report: dict) -> str:
        context = get_current_context()
        context["report_label"] = f"{report['year']} No {report['number']:02d}"

        resp = requests.get(report["url"], headers=HEADERS, timeout=120)
        resp.raise_for_status()
        # real PDFs always start with %PDF
        if not resp.content.startswith(b"%PDF"):
            raise ValueError(f"Not a PDF: {report['url']}")

        folder = PDF_DIR / str(report["year"])
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"wer_{report['year']}_no_{report['number']:02d}.pdf"
        path.write_bytes(resp.content)

        PostgresHook(postgres_conn_id=CONN_ID).run(
            """INSERT INTO raw.wer_files (year, volume, number, url, file_path, size_bytes)
               VALUES (%s, %s, %s, %s, %s, %s)
               ON CONFLICT (year, number) DO NOTHING;""",
            parameters=(report["year"], report["volume"], report["number"],
                        report["url"], str(path), len(resp.content)),
        )
        print(f"Saved {path} ({len(resp.content) / 1024:.0f} KB)")
        time.sleep(5)  # polite pause
        return str(path)

    table = create_table()
    reports = find_reports()
    table >> reports
    download.expand(report=pick_new(reports))


download_wer_pdfs()