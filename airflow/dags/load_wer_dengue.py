from pathlib import Path

import pendulum
from airflow.providers.postgres.hooks.postgres import PostgresHook
from airflow.sdk import dag, task

from denguewatch_lib.assets import RAW_DENGUE, WER_PDFS
from denguewatch_lib.wer_parser import WerOutOfScope, is_copy_of, parse_wer

CONN_ID = "dengue_db"
PDF_DIR = Path("/opt/airflow/wer_pdfs")
SOURCE = "epid_wer"
REGIONS_PER_WEEK = 26

UPSERT_SQL = """
    INSERT INTO raw.dengue_weekly
        (source, year, week, start_date, end_date, district, cases, source_file)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (source, year, week, district) DO UPDATE SET
        start_date  = EXCLUDED.start_date,
        end_date    = EXCLUDED.end_date,
        cases       = EXCLUDED.cases,
        source_file = EXCLUDED.source_file,
        loaded_at   = now();
"""


@dag(
    dag_id="load_wer_dengue",
    schedule=[WER_PDFS],
    start_date=pendulum.datetime(2026, 1, 1, tz="Asia/Colombo"),
    catchup=False,
    max_active_runs=1,
    tags=["denguewatch", "ingest", "dengue"],
    doc_md=__doc__,
)
def load_wer_dengue():

    @task
    def parse_all() -> dict:
        """Parse every downloaded PDF; stop if any of them fails."""
        pdfs = sorted(PDF_DIR.glob("*/wer_*_no_*.pdf"))
        if not pdfs:
            raise ValueError(f"No WER PDFs found in {PDF_DIR}")

        weeks, failed = [], []
        for pdf in pdfs:
            try:
                weeks.append(parse_wer(pdf) | {"file": pdf.name})
            except WerOutOfScope as err:
                print(f"SKIP {pdf.name}: {err}")
            except Exception as err:
                failed.append(f"{pdf.name}: {type(err).__name__}: {err}")
        if failed:
            raise ValueError(
                "Could not parse these reports:\n" + "\n".join(failed))

        weeks.sort(key=lambda w: (w["year"], w["week"]))
        keys = [(w["year"], w["week"]) for w in weeks]
        if len(keys) != len(set(keys)):
            raise ValueError(f"Two reports claim the same week: {keys}")

        copies = {
            (cur["year"], cur["week"])
            for prev, cur in zip(weeks, weeks[1:])
            if cur["year"] == prev["year"]
            and cur["week"] == prev["week"] + 1
            and is_copy_of(prev, cur)
        }
        for year, week in sorted(copies):
            print(
                f"COPY {year}-W{week:02d}: identical to the previous week -> NOT loaded")

        rows = [
            (
                SOURCE, w["year"], w["week"],
                w["week_start"].isoformat(), w["week_end"].isoformat(),
                r["region"], r["cases"], w["file"],
            )
            for w in weeks
            if (w["year"], w["week"]) not in copies
            for r in w["rows"]
        ]
        print(
            f"Parsed {len(weeks)} weeks, excluded {len(copies)} copy week(s), {len(rows)} rows to load")
        return {"rows": rows, "copy_weeks": sorted(copies)}

    @task
    def load(parsed: dict) -> dict:
        """Upsert the rows; remove any copy-paste weeks loaded in the past."""
        rows = parsed["rows"]
        conn = PostgresHook(postgres_conn_id=CONN_ID).get_conn()
        try:
            with conn.cursor() as cur:
                for year, week in parsed["copy_weeks"]:
                    cur.execute(
                        "DELETE FROM raw.dengue_weekly WHERE source = %s AND year = %s AND week = %s",
                        (SOURCE, year, week),
                    )
                cur.executemany(UPSERT_SQL, rows)
            conn.commit()
        finally:
            conn.close()
        print(f"Upserted {len(rows)} rows into raw.dengue_weekly")
        return {
            "rows": len(rows),
            "cases": sum(r[6] for r in rows),
            "weeks": len({(r[1], r[2]) for r in rows}),
        }

    @task(outlets=[RAW_DENGUE])
    def quality_check(loaded: dict):
        """Database must match exactly what we parsed; only then trigger dbt."""
        hook = PostgresHook(postgres_conn_id=CONN_ID)
        rows, regions, weeks, cases = hook.get_first(
            """
            SELECT count(*), count(DISTINCT district),
                   count(DISTINCT (year, week)), coalesce(sum(cases), 0)
            FROM raw.dengue_weekly
            WHERE source = %s
            """,
            parameters=(SOURCE,),
        )
        print(
            f"In database: {rows} rows, {regions} regions, {weeks} weeks, {cases} cases")
        problems = []
        if rows != loaded["rows"]:
            problems.append(f"rows {rows} != loaded {loaded['rows']}")
        if regions != REGIONS_PER_WEEK:
            problems.append(f"regions {regions} != {REGIONS_PER_WEEK}")
        if rows != weeks * REGIONS_PER_WEEK:
            problems.append(
                f"{rows} rows is not {weeks} weeks x {REGIONS_PER_WEEK}")
        if cases != loaded["cases"]:
            problems.append(f"cases {cases} != loaded {loaded['cases']}")
        if problems:
            raise ValueError("Quality check failed: " + "; ".join(problems))
        print("Quality check passed")

    quality_check(load(parse_all()))


load_wer_dengue()
