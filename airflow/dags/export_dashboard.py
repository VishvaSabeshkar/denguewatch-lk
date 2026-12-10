import json
import os
from pathlib import Path

import pendulum
from airflow.sdk import dag, task
from airflow.providers.postgres.hooks.postgres import PostgresHook

from denguewatch_lib.assets import DASHBOARD_JSON, MARTS_RISK

CONN_ID = "dengue_db"
OUT_DIR = Path("/opt/airflow/dashboard_data")
HISTORY_WEEKS = 156  # about 3 years of weekly points for the trend charts
TZ = "Asia/Colombo"


def query_json(sql: str, params=None):
    """Run a query whose single value is JSON built by Postgres; return it as Python data."""
    return PostgresHook(postgres_conn_id=CONN_ID).get_first(sql, parameters=params)[0]


def write_json(name: str, data) -> int:
    """Write to a .tmp file first, then rename → the website never sees a half-written file."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tmp = OUT_DIR / f"{name}.tmp"
    tmp.write_text(json.dumps(data, ensure_ascii=False,
                   separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, OUT_DIR / name)  # atomic swap
    size = (OUT_DIR / name).stat().st_size
    print(f"Wrote {name}: {size / 1024:.1f} KB")
    return size


@dag(
    dag_id="export_dashboard",
    # runs whenever transform_dbt refreshes the risk table
    schedule=[MARTS_RISK],
    start_date=pendulum.datetime(2026, 11, 1, tz=TZ),
    catchup=False,
    max_active_runs=1,
    tags=["denguewatch", "export", "dashboard"],
)
def export_dashboard():

    @task
    def export_latest() -> dict:
        rows = query_json("""
            SELECT coalesce(json_agg(t ORDER BY t.district), '[]'::json) FROM (
                SELECT r.district,
                       d.province,
                       d.latitude::float8          AS lat,
                       d.longitude::float8         AS lon,
                       r.week_start,
                       r.week_end,
                       r.cases,
                       r.cases_2w_avg::float8      AS cases_2w_avg,
                       r.baseline_median::float8   AS baseline_median,
                       r.baseline_p75::float8      AS baseline_p75,
                       r.times_normal::float8      AS times_normal,
                       r.risk_level,
                       r.risk_reason,
                       coalesce(r.rain_alarm, false) AS rain_alarm,
                       r.rain_mm_week::float8      AS rain_mm_week
                FROM marts.fct_district_week_risk r
                JOIN marts.dim_districts d USING (district)
                WHERE r.week_start = (SELECT max(week_start) FROM marts.fct_district_week_risk)
            ) t;
        """)
        if len(rows) != 25:  # quality gate: never publish a map with missing districts
            raise ValueError(
                f"latest.json would have {len(rows)} districts, expected 25")
        write_json("latest.json", rows)
        levels = {}
        for r in rows:
            levels[r["risk_level"]] = levels.get(r["risk_level"], 0) + 1
        return {"week_start": rows[0]["week_start"], "week_end": rows[0]["week_end"], "levels": levels}

    @task
    def export_history() -> int:
        rows = query_json("""
            SELECT coalesce(json_agg(t ORDER BY t.district, t.week_start), '[]'::json) FROM (
                SELECT district,
                       week_start,
                       cases,
                       cases_2w_avg::float8    AS cases_2w_avg,
                       baseline_median::float8 AS baseline_median,
                       baseline_p75::float8    AS baseline_p75,
                       risk_level,
                       rain_mm_week::float8    AS rain_mm_week
                FROM marts.fct_district_week_risk
                WHERE week_start > (SELECT max(week_start) FROM marts.fct_district_week_risk) - %s * 7
            ) t;
        """, params=(HISTORY_WEEKS,))
        write_json("history.json", rows)
        return len(rows)

    @task
    def export_yearly() -> int:
        rows = query_json("""
            SELECT coalesce(json_agg(t ORDER BY t.year), '[]'::json) FROM (
                SELECT year,
                       sum(cases) AS cases,
                       round(100.0 * avg((risk_level = 'High')::int), 1)::float8  AS pct_high,
                       round(100.0 * avg((risk_level = 'Watch')::int), 1)::float8 AS pct_watch,
                       round(100.0 * avg((risk_level = 'Low')::int), 1)::float8   AS pct_low
                FROM marts.fct_district_week_risk
                WHERE year >= 2015
                GROUP BY year
            ) t;
        """)
        write_json("yearly.json", rows)
        return len(rows)

    @task(outlets=[DASHBOARD_JSON])
    def export_meta(latest: dict, history_rows: int, yearly_rows: int):
        meta = {
            "generated_at": pendulum.now(TZ).to_iso8601_string(),
            "latest_week_start": latest["week_start"],
            "latest_week_end": latest["week_end"],
            "levels_latest_week": latest["levels"],
            "history_rows": history_rows,
            "yearly_rows": yearly_rows,
            "method": "Endemic channel per district on a 2-week average of cases (this week and "
                      "last week, to smooth out batch reporting), compared with the median and "
                      "75th percentile of the same season over the previous 5 years. High needs "
                      "2 consecutive weeks and at least 10 cases; rain 7-11 weeks earlier is "
                      "shown as a context badge.",
            "disclaimer": "Risk signal from provisional weekly reports. Not a medical forecast.",
            "sources": [
                {"name": "Epidemiology Unit, Ministry of Health, Sri Lanka (Weekly Epidemiological Reports)",
                 "url": "https://www.epid.gov.lk"},
                {"name": "denguedatahub by Thiyanga S. Talagala (GPL-3)",
                 "url": "https://denguedatahub.netlify.app/"},
                {"name": "Weather data by Open-Meteo.com (CC BY 4.0)",
                 "url": "https://open-meteo.com/"},
            ],
        }
        write_json("meta.json", meta)

    export_meta(export_latest(), export_history(), export_yearly())


export_dashboard()
