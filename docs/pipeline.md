# Pipeline

This document describes the nine Airflow DAGs of DengueWatch LK: what starts them, what they do, which data they update, and how they behave when something fails.

All times are in the `Asia/Colombo` time zone. The code is in `airflow/dags/`, and shared functions are in `airflow/dags/denguewatch_lib/`.

## 1. Orchestration

Only two DAGs run on a schedule. The others are started by Airflow assets or by hand. An asset is a named piece of data. A task updates its asset only when it succeeds, and this starts the DAGs that depend on it.

```mermaid
flowchart LR
    dl["download_wer_pdfs<br/>daily 08:00"] --> a1[("wer_pdfs")]
    a1 --> lw["load_wer_dengue"]
    lw --> a2[("raw_dengue_weekly")]
    ldh["load_dengue_history<br/>manual"] --> a2
    iw["ingest_weather<br/>daily 06:00"] --> a3[("raw_weather_daily")]
    bw["backfill_weather_history<br/>manual"] --> a3
    a2 --> t{"OR"}
    a3 --> t
    t --> td["transform_dbt"]
    td --> a4[("marts_district_week_risk")]
    a4 --> ed["export_dashboard"]
    ed --> a5[("dashboard_json")]
    a5 --> pd["publish_dashboard"]
```

`load_districts` is not connected to an asset. It is run once during setup.

| Asset | Updated by | Starts |
| --- | --- | --- |
| `wer_pdfs` | `download_wer_pdfs`, for each downloaded file | `load_wer_dengue` |
| `raw_dengue_weekly` | `load_wer_dengue`, `load_dengue_history` | `transform_dbt` |
| `raw_weather_daily` | `ingest_weather`, `backfill_weather_history` | `transform_dbt` |
| `marts_district_week_risk` | `transform_dbt` | `export_dashboard` |
| `dashboard_json` | `export_dashboard` | `publish_dashboard` |

Asset names are defined in `denguewatch_lib/assets.py`.

### Missed schedules

Schedules work only while the containers are running. Catch-up is turned off, so after a break Airflow runs only the most recent missed run of each scheduled DAG:

- `ingest_weather` loads the last seven days. A longer gap is filled with `backfill_weather_history`.
- `download_wer_pdfs` compares all listed reports with the reports already downloaded, so a break of any length is covered.

## 2. A weekly update

```mermaid
sequenceDiagram
    participant S as Airflow scheduler
    participant D as download_wer_pdfs
    participant L as load_wer_dengue
    participant T as transform_dbt
    participant E as export_dashboard
    participant P as publish_dashboard
    participant G as GitHub
    participant V as Vercel

    S->>D: daily at 08:00
    D->>D: read report list, log the check
    alt website unavailable or no new report
        D-->>S: end without error
    else new report
        D->>D: download and check the PDF
        D-->>L: asset wer_pdfs
        L->>L: parse, validate, save, verify
        L-->>T: asset raw_dengue_weekly
        T->>T: build models, run data tests
        T-->>E: asset marts_district_week_risk
        E->>E: write four JSON files
        E-->>P: asset dashboard_json
        P->>P: validate and compare with GitHub
        opt dengue data changed
            P->>G: one commit
            G->>V: deploy
        end
    end
```

## 3. Setup DAGs

### `load_districts`

| Property | Value |
| --- | --- |
| Trigger | Manual |
| Tasks | `create_table`, `read_csv`, `upsert` |
| Writes | `raw.districts` |
| Validation | The CSV file contains exactly 25 districts |

This DAG must run before the weather DAGs, because they read the district coordinates from `raw.districts`.

### `backfill_weather_history`

| Property | Value |
| --- | --- |
| Trigger | Manual, with `start_date` (default `2010-01-01`) and `end_date` (default: seven days ago) |
| Tasks | `create_table`, `get_districts`, `backfill_district` (25 mapped tasks), `summary` |
| Writes | `raw.weather_daily` |
| Asset | `raw_weather_daily` |
| Retries | `backfill_district`: 5, every 65 minutes |
| Concurrency | One run, one district at a time |

Weather is requested one year at a time, with a pause of 10 seconds between requests. Each year is saved immediately, and years that are already complete are skipped. An interrupted run therefore continues where it stopped. The retry delay is longer than one hour because the weather API has an hourly limit.

### `load_dengue_history`

| Property | Value |
| --- | --- |
| Trigger | Manual |
| Tasks | `create_table`, `load_csv`, `quality_check` |
| Writes | `raw.dengue_weekly` with source `denguedatahub` |
| Asset | `raw_dengue_weekly` |
| Validation | At least 25,000 rows, 26 region names, no negative counts |

The asset is updated by `load_csv`, before `quality_check` runs. A failed quality check is shown in Airflow, but it does not stop `transform_dbt`.

## 4. Scheduled DAGs

### `ingest_weather`

| Property | Value |
| --- | --- |
| Trigger | Daily at 06:00 |
| Tasks | `create_table`, `get_districts`, `fetch_weather` (25 mapped tasks), `upsert` |
| Writes | `raw.weather_daily` |
| Asset | `raw_weather_daily` |
| Retries | `fetch_weather`: 3, every 2 minutes |
| Concurrency | Up to 5 districts at a time |
| Validation | All 25 districts returned data |

Each run loads the seven days before its logical date. If a district still fails after all retries, nothing is saved, and the next daily run covers the same days again.

### `download_wer_pdfs`

| Property | Value |
| --- | --- |
| Trigger | Daily at 08:00, or manual with `year` |
| Tasks | `create_table`, `find_reports`, `pick_new`, `download` (one mapped task per new report) |
| Writes | PDF files in `data/wer_pdfs/<year>/`, `raw.wer_files`, `raw.source_checks` |
| Asset | `wer_pdfs` |
| Retries | `download`: 3, every 5 minutes |
| Concurrency | One run, up to 2 downloads at a time |
| Validation | Each file starts with `%PDF` |

`find_reports` reads the report list of the Epidemiology Unit and selects the English reports of the current and the previous year. Years before 2026 are not selected, because their data comes from the historical dataset.

The report list is requested up to three times, after 0, 1 and 3 minutes. The result decides how the run ends:

| Result | Behaviour |
| --- | --- |
| Reports found | New reports are downloaded |
| HTTP 403, 429, 500, 502, 503, 504, 508 or 509, a bandwidth message, or no connection | The check is logged and the run ends without an error |
| Page available, but no report links | The check is logged and the run fails, because the website has probably changed |
| Any other HTTP error, such as 404 | The run fails |

Requests identify the project and contain a link to the repository. There is a pause of five seconds after each download.

## 5. Asset-driven DAGs

### `load_wer_dengue`

| Property | Value |
| --- | --- |
| Trigger | Asset `wer_pdfs` |
| Tasks | `parse_all`, `load`, `quality_check` |
| Writes | `raw.dengue_weekly` with source `epid_wer` |
| Asset | `raw_dengue_weekly`, updated by `quality_check` |
| Concurrency | One run |
| Validation | Report checks before saving, database check after saving |

1. `parse_all` reads every downloaded report, not only the new one. If one report cannot be read, the task fails and nothing is saved. Weeks that repeat the numbers of the week before in all 26 regions are left out.
2. `load` saves all rows in one transaction and removes copied weeks that were saved earlier.
3. `quality_check` compares the number of rows, regions, weeks and cases in the database with the parsed data.

### `transform_dbt`

| Property | Value |
| --- | --- |
| Trigger | Asset `raw_weather_daily` or `raw_dengue_weekly` |
| Tasks | `dbt_build` |
| Writes | Schemas `seeds`, `staging`, `intermediate` and `marts` |
| Asset | `marts_district_week_risk` |
| Retries | 1, after 5 minutes |
| Concurrency | One run |
| Validation | 31 data tests, of which two only give a warning |

The task runs `dbt build --exclude tag:analysis`, which builds the seeds and models and tests them in order of dependency. The analysis models validate the risk method and are run by hand.

### `export_dashboard`

| Property | Value |
| --- | --- |
| Trigger | Asset `marts_district_week_risk` |
| Tasks | `export_latest`, `export_history`, `export_yearly`, then `export_meta` |
| Writes | `latest.json`, `history.json`, `yearly.json` and `meta.json` in `exports/dashboard_data/` |
| Asset | `dashboard_json` |
| Concurrency | One run |
| Validation | `latest.json` contains exactly 25 districts |

Each file is written under a temporary name and then renamed, so an incomplete file is never read. `export_meta` runs last and updates the asset.

### `publish_dashboard`

| Property | Value |
| --- | --- |
| Trigger | Asset `dashboard_json` |
| Tasks | `publish` |
| Writes | One commit to `frontend/public/data/` on `main` |
| Retries | 3, every 10 minutes |
| Concurrency | One run |
| Validation | All four files exist, are valid JSON, and contain 25 districts |

Files are compared with the repository by their Git blob hash, and only changed files are uploaded. `meta.json` contains the export time and differs after every run, so a change in this file alone does not create a commit. The branch is never force-pushed.

`GITHUB_TOKEN` and `GITHUB_REPO` must be set in `.env`.

## 6. Repeated runs

Every DAG can be run again without creating duplicates.

| Data | Key or method |
| --- | --- |
| `raw.districts` | `district` |
| `raw.weather_daily` | `district`, `day` |
| `raw.dengue_weekly` | `source`, `year`, `week`, `district` |
| `raw.wer_files` | `year`, `number` |
| dbt models | Rebuilt from the raw tables |
| JSON files | Replaced |
| GitHub | No commit if the dengue data is unchanged |

`raw.source_checks` is a log. Each run of `download_wer_pdfs` adds one row, except after an unexpected HTTP error such as 404.

## 7. Recovery after a failure

A failed task does not update its asset, so the DAGs after it do not start. The website keeps the last published data.

| Failure | Recovery |
| --- | --- |
| `ingest_weather` | The next daily run loads the same days again |
| `backfill_weather_history` | Trigger it again. Complete years are skipped |
| `download_wer_pdfs`, one report | The next daily run tries the report again |
| `load_wer_dengue` | Correct the cause and trigger the DAG by hand. It does not start again by itself, because the report is already downloaded |
| `transform_dbt` | Correct the cause and trigger it by hand, or wait for the next weather update |
| `export_dashboard` | Trigger it by hand, or wait for the next successful `transform_dbt` run |
| `publish_dashboard` | Correct the cause, for example an expired token, and trigger it by hand |

A DAG is triggered by hand in the Airflow interface or from the command line:

```bash
docker exec denguewatch-airflow airflow dags trigger load_wer_dengue
```

## Related documents

- [Architecture](architecture.md): containers, data flow and deployment
- [Risk methodology](risk-methodology.md): how the risk level is calculated and validated
- [README](../README.md): installation, first load and commands