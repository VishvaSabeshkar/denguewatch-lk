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
- **Watch:** above the median, with at least 10 cases.
- **Low:** otherwise.

The median is used because weekly counts are right-skewed. Rainfall 7–11 weeks earlier is kept as context only: a backtest showed it raises the likelihood of High weeks (relative risk 1.51) but gives no useful lead time at outbreak onset.

Validation on historical data: 82.6% of district-weeks were High during the 2017 epidemic, while 76.7–93.4% were Low in the quiet years 2015, 2020 and 2021.

Full method, references and results: [`docs/risk-methodology.md`](docs/risk-methodology.md).

---

## Data quality

The PDF table is printed sideways and is rebuilt from character positions (pdfplumber, no OCR). Every report is validated before loading:

- all 26 health regions and the national total row are present;
- regions sum to the national total, for weekly and year-to-date columns;
- the week is derived from the report title and cross-checked against the typed date;
- weeks identical to the previous week across all regions are rejected as copy errors.

A separate script, `scripts/check_region_growth.py`, confirms that each region's year-to-date value grows by exactly its weekly value. It is run by hand.

These checks identified one duplicated week in the 2026 reports, which is excluded. Loaded 2026 totals agree with independent National Dengue Control Unit figures to within 1% before the excluded week.

The warehouse is protected by 31 dbt data tests. Exports and publishing have their own quality gates (25 districts, valid JSON), and every load is an idempotent upsert.

---

## Tech stack

| Area | Tools |
| --- | --- |
| Orchestration | Apache Airflow 3.4 (standalone, LocalExecutor) |
| Storage | PostgreSQL 16 |
| Transformation | dbt Core 1.11, dbt-postgres |
| Extraction | Python 3.13, requests, pdfplumber |
| Runtime | Docker Compose (2 containers) |
| Frontend | React, Vite, TypeScript, Recharts, d3-geo |
| Hosting | Vercel |
| Quality | pytest, ruff, dbt tests, GitHub Actions |

---

## Getting started

**Requirements:** Docker Desktop (WSL 2 on Windows), Git, about 5 GB of free disk space and 6 GB of memory for Docker.

```bash
git clone https://github.com/VishvaSabeshkar/denguewatch-lk.git
cd denguewatch-lk
cp .env.example .env        # set AIRFLOW_JWT_SECRET; GITHUB_TOKEN is only needed for publishing
docker compose build
docker compose up -d
```

Airflow is available at http://localhost:8080 (local access only).

**First load, in order:**

1. Trigger `load_districts`.
2. Trigger `backfill_weather_history` with start date `2010-01-01`. It respects the free API's rate limits and can take about 1.5 hours.
3. Trigger `load_dengue_history`.
4. Unpause the remaining DAGs. From then on, ingestion, transformation, export and publishing run automatically.

**Publishing (optional):** set `GITHUB_TOKEN` in `.env` to a fine-grained token scoped to this repository with *Contents: read and write*. Without it, everything except `publish_dashboard` works; exports are written to `exports/dashboard_data/`.

**Frontend (local):**

```bash
cd frontend
npm ci
npm run dev
```

---

## Testing and CI

```bash
# unit and DAG integrity tests (inside the Airflow container)
docker exec denguewatch-airflow python -m pytest /opt/airflow/tests -q -p no:cacheprovider

# warehouse tests
docker exec denguewatch-airflow dbt build --exclude tag:analysis
```

The test suite covers the PDF parser (week rules, name matching, validation and regression checks against real reports), the publishing quality gate, CSV parsing and DAG integrity. Tests that need the downloaded PDFs skip automatically when they are absent.

GitHub Actions runs on every push and pull request:

| Job | Checks |
| --- | --- |
| Lint | ruff (bug-level rules) |
| Pipeline | builds the Docker image, runs pytest and `dbt parse` with no network or database |
| Frontend | `npm ci` and a production build |

---

## Repository layout

```
airflow/dags/            DAGs and the shared library (denguewatch_lib)
dbt/                     dbt project: models, seeds, tests, macros
data/seeds/              district reference data
data/raw/                historical case snapshot
frontend/                React site; public/data is written by the publishing DAG
scripts/                 one-off exploration and validation scripts
tests/                   pytest suite
docs/                    documentation by topic and as one PDF
.github/workflows/       CI
```

Downloaded PDFs (`data/wer_pdfs/`), local exports (`exports/`) and secrets (`.env`) are not committed.

---

## Data sources

| Source | Use | Licence |
| --- | --- | --- |
| [Epidemiology Unit, Ministry of Health, Sri Lanka](https://www.epid.gov.lk) | Weekly Epidemiological Reports (2026) | Public data |
| [denguedatahub](https://denguedatahub.netlify.app/), Thiyanga S. Talagala | Weekly cases, 2006–2025 | GPL-3 |
| [Open-Meteo](https://open-meteo.com/) | Daily weather | CC BY 4.0 |
| [geoBoundaries](https://www.geoboundaries.org/) | District boundaries | ODbL 1.0 |

## Limitations

- Weekly counts are provisional and can differ from final annual totals.
- Health regions do not map exactly to districts (Kalmunai is merged into Ampara).
- Weather is taken at one point per district.
- Data is updated only when the official reports are published and reachable.
- Known gaps: 20–28 December 2025 (between sources) and the week of 22 June 2026 (duplicated in the source).

## License

Code is released under the [MIT License](LICENSE). Data remains subject to the licences of its sources.
