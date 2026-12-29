# DengueWatch LK

[![CI](https://github.com/VishvaSabeshkar/denguewatch-lk/actions/workflows/ci.yml/badge.svg)](https://github.com/VishvaSabeshkar/denguewatch-lk/actions/workflows/ci.yml)
[![Live site](https://img.shields.io/badge/live-denguewatch--lk-F62440)](https://denguewatch-lk-psi.vercel.app/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Weekly dengue risk signal for Sri Lanka's 25 districts.

DengueWatch LK is an ELT pipeline that ingests the Epidemiology Unit's Weekly Epidemiological Reports (PDF), historical case data and daily weather, models them in PostgreSQL with dbt, and classifies every district-week as **Low**, **Watch** or **High** relative to that district's own seasonal baseline. Results are published as static JSON to a React site that redeploys automatically when new data passes validation.

**Live site:** https://denguewatch-lk-psi.vercel.app/

**Full documentation:** [DengueWatch LK Documentation (PDF)](docs/DengueWatch%20LK%20Documentation.pdf)

**By topic:** [Architecture](docs/architecture.md) | [Pipeline](docs/pipeline.md) | [Data model](docs/data-model.md) | [Data quality](docs/data-quality.md) | [Risk methodology](docs/risk-methodology.md) | [Deployment](docs/deployment.md) | [Operations](docs/operations.md) | [Testing](docs/testing.md)

> This is a risk signal derived from provisional surveillance data. It is not a medical forecast or medical advice.

---

## Architecture

```mermaid
flowchart LR
    subgraph Sources
        epid["Epidemiology Unit<br/>weekly PDF reports"]
        hub["denguedatahub<br/>2006–2025"]
        meteo["Open-Meteo<br/>daily weather"]
    end

    subgraph Local["Docker Compose"]
        af["Airflow 3.4<br/>(9 DAGs)"]
        pg[("PostgreSQL 16<br/>warehouse")]
        dbt["dbt Core 1.11<br/>models + tests"]
    end

    gh["GitHub<br/>frontend/public/data"]
    vc["Vercel<br/>React static site"]

    epid --> af
    hub --> af
    meteo --> af
    af --> pg
    dbt --> pg
    af -->|"JSON export + commit<br/>(GitHub API)"| gh
    gh -->|"auto deploy"| vc
```

The pipeline runs locally; only validated static files are published. No database or API is exposed to the internet.

### Orchestration

Scheduling is data-driven: each DAG emits an Airflow asset when its write completes, and downstream DAGs are triggered by those assets.

```mermaid
flowchart LR
    dl["download_wer_pdfs"] --> a1[("wer_pdfs")] --> lw["load_wer_dengue"]
    lw --> a2[("raw_dengue_weekly")]
    ldh["load_dengue_history"] --> a2
    iw["ingest_weather"] --> a3[("raw_weather_daily")]
    bw["backfill_weather_history"] --> a3
    a2 --> t{"OR"}
    a3 --> t
    t --> td["transform_dbt"] --> a4[("marts_district_week_risk")]
    a4 --> ed["export_dashboard"] --> a5[("dashboard_json")]
    a5 --> pd["publish_dashboard"]
```

| DAG | Trigger | Purpose |
| --- | --- | --- |
| `load_districts` | Manual | Seed the 25 districts and coordinates |
| `ingest_weather` | Daily 06:00 | Last 7 days of weather per district (self-healing window) |
| `backfill_weather_history` | Manual | Weather history from 2010, resumable and rate-limit aware |
| `load_dengue_history` | Manual | Historical weekly cases, 2006–2025 |
| `download_wer_pdfs` | Daily 08:00 | Download new reports; skips cleanly and logs when the source is unavailable |
| `load_wer_dengue` | Asset | Parse and validate PDF tables, upsert weekly cases |
| `transform_dbt` | Asset (weather OR dengue) | `dbt build` with all tests; failures stop downstream publishing |
| `export_dashboard` | Asset | Write `latest`, `history`, `yearly` and `meta` JSON atomically |
| `publish_dashboard` | Asset | Commit changed data files to GitHub in a single commit |

### Data model

| Layer | Schema | Contents |
| --- | --- | --- |
| Raw | `raw` | Source data as loaded: districts, daily weather, weekly cases, downloaded reports, source availability log |
| Seeds | `seeds` | Region-name aliases (26 health regions → 25 districts), NDCU cross-check totals |
| Staging | `staging` | Cleaned names and dates, one row per source row |
| Intermediate | `intermediate` | Endemic channel and rainfall context |
| Marts | `marts` | `dim_districts`, `fct_district_week`, `fct_district_week_risk` (grain: district × week) |
| Analysis | `analysis` | Method validation (lag correlation, backtest, NDCU cross-check); excluded from the daily build |

---

## Risk method

Each district-week is compared with the same district at the same time of year (±10 days) over the previous five years:

- **Baseline:** median (normal) and 75th percentile (upper edge of normal) of past values.
- **Signal:** two-week average of cases, compared with a baseline built on two-week averages. This absorbs batch reporting.
- **High:** above the 75th percentile for two consecutive weeks, with at least 10 cases.
-