# Architecture

This document describes the structure of DengueWatch LK: the systems it connects to, its building blocks, how data moves through them, where each part runs, and the reasons behind the main technical choices.

DengueWatch LK consists of a **batch pipeline** that runs locally in Docker and a **static website** hosted on Vercel. The two parts share no server or database. The pipeline commits validated JSON files to the GitHub repository, and the website is rebuilt from them.

## 1. System context

```mermaid
flowchart LR
    epid["Epidemiology Unit<br/>weekly reports (PDF)"]
    meteo["Open-Meteo<br/>daily weather (API)"]
    hub["denguedatahub<br/>cases 2006–2025"]
    dw(["DengueWatch LK<br/>pipeline and website"])
    dev["Maintainer"]
    users["Website visitors"]

    epid --> dw
    meteo --> dw
    hub --> dw
    dev -->|"runs the pipeline"| dw
    dw -->|"weekly risk level<br/>for 25 districts"| users
```

| External system                       | Role                                                              | Access                                        |
| ------------------------------------- | ----------------------------------------------------------------- | --------------------------------------------- |
| Epidemiology Unit, Ministry of Health | Official weekly dengue cases for 26 health regions                | Public web page and PDF files                 |
| Open-Meteo                            | Daily rainfall and temperature for the main town of each district | JSON API without a key                        |
| denguedatahub                         | Historical weekly cases, 2006–2025                                | Loaded once from a CSV file in the repository |
| GitHub                                | Stores the code and the published data, runs CI                   | Git Data API with a fine-grained token        |
| Vercel                                | Builds and serves the website                                     | Deploys on every push to `main`               |

## 2. Containers

A container is a separately running application or data store.

```mermaid
flowchart TB
    subgraph local["Local machine: Docker Compose"]
        subgraph af["denguewatch-airflow"]
            dags["Airflow 3.4<br/>9 DAGs"]
            dbt["dbt Core 1.11<br/>own virtual environment"]
        end
        subgraph pg["denguewatch-postgres (PostgreSQL 16)"]
            meta[("airflow<br/>Airflow metadata")]
            wh[("warehouse<br/>project data")]
        end
        exp[/"exports/dashboard_data<br/>JSON files"/]
    end
    gh["GitHub repository<br/>frontend/public/data"]
    web["Website on Vercel<br/>React, static files"]

    dags --> meta
    dags -->|"loads raw data"| wh
    dags -->|"starts"| dbt
    dbt -->|"builds and tests models"| wh
    dags -->|"writes"| exp
    dags -->|"commits changed files"| gh
    gh -->|"deploys"| web
```

| Container              | Responsibility                                                       | Code                                  |
| ---------------------- | -------------------------------------------------------------------- | ------------------------------------- |
| `denguewatch-airflow`  | Schedules and runs all pipeline steps, including dbt                 | `airflow/dags/`, `dbt/`, `Dockerfile` |
| `denguewatch-postgres` | Holds two separate databases: `airflow` and `warehouse`              | `docker/postgres-init/`               |
| Website                | Displays the published JSON files. It does not calculate risk levels | `frontend/`                           |

Airflow runs in standalone mode with the LocalExecutor, so the API server, scheduler, DAG processor and triggerer share one container.

## 3. Data flow

```mermaid
flowchart LR
    src["Sources"]
    raw[("raw")]
    stg[("staging")]
    int[("intermediate")]
    marts[("marts")]
    json[/"JSON files"/]
    site["Website"]

    src -->|"load unchanged"| raw
    raw -->|"clean names<br/>and dates"| stg
    stg -->|"weekly facts"| marts
    marts -->|"weekly cases"| int
    int -->|"normal range<br/>and rainfall"| marts
    marts -->|"export"| json
    json -->|"commit and deploy"| site
```

| Stage            | Performed by                                                                        | Condition to continue                              |
| ---------------- | ----------------------------------------------------------------------------------- | -------------------------------------------------- |
| Extract and load | `ingest_weather`, `download_wer_pdfs`, `load_wer_dengue` and the one-time load DAGs | Source data is complete and matches its own totals |
| Transform        | `transform_dbt`                                                                     | No dbt test with error severity fails              |
| Export           | `export_dashboard`                                                                  | Exactly 25 districts are present                   |
| Publish          | `publish_dashboard`                                                                 | Files are valid and the dengue data has changed    |

Each stage starts when the previous one updates its Airflow asset. If a stage fails, the following stages do not run and the website keeps the last published data. The orchestration graph is shown in the [README](../README.md#orchestration).

`marts` and `intermediate` exchange data in both directions at schema level: `fct_district_week` feeds the intermediate models, and these feed `fct_district_week_risk`. The dependencies between the models contain no cycle.

## 4. Deployment

```mermaid
flowchart LR
    subgraph laptop["Local machine (Docker Desktop)"]
        af["denguewatch-airflow<br/>127.0.0.1:8080"]
        pg["denguewatch-postgres<br/>127.0.0.1:5433"]
        vol[("volume<br/>postgres-data")]
        env[/".env<br/>secrets"/]
    end
    subgraph github["GitHub"]
        repo["main branch"]
        ci["Actions<br/>lint, pipeline, frontend"]
    end
    subgraph vercel["Vercel"]
        cdn["Static website"]
    end
    browser["Browser"]

    env --> af
    af --> pg
    pg --> vol
    af -->|"HTTPS"| repo
    repo -->|"code changes"| ci
    repo -->|"every push"| cdn
    browser -->|"HTTPS"| cdn
```

| Part                     | Runs on                                   | Updated by                                                   |
| ------------------------ | ----------------------------------------- | ------------------------------------------------------------ |
| Airflow, dbt, PostgreSQL | Local machine                             | Daily schedules and assets while Docker is running           |
| Published data           | `frontend/public/data/` in the repository | `publish_dashboard`, in one commit                           |
| Website                  | Vercel, root directory `frontend`         | Every push to `main`                                         |
| CI                       | GitHub Actions                            | Pushes and pull requests to `main`, except data-only commits |

Both container ports are bound to `127.0.0.1` and cannot be reached from other machines. Secrets are read from `.env`, which is excluded from Git. The website needs no environment variables.

## 5. Design principles

- **Raw data is kept.** Sources are stored unchanged and cleaned in SQL. A corrected rule is applied by running dbt again, without a new download.
- **Steps start when data is ready.** Only the weather and report downloads use a schedule. All later steps are triggered by assets, which are updated after the write has finished.
- **Failures stop publishing.** Validation takes place at every stage, and incorrect data does not replace correct data.
- **Every step can be repeated.** Loads insert or update rows by their natural key, so a second run creates no duplicates.
- **An unavailable source is expected.** When the report website is offline, the check is logged in `raw.source_checks` and the run ends without an error.
- **The public part is static.** Visitors download files only. No database, API or login is exposed to the internet.

## 6. Technology choices

| Area             | Choice                                  | Alternative                                        | Reason                                             |
| ---------------- | --------------------------------------- | -------------------------------------------------- | -------------------------------------------------- |
| Processing order | ELT                                     | ETL                                                | Raw data remains available for corrections         |
| Orchestration    | Airflow 3.4, standalone                 | Standard Compose setup with about eight containers | Fits within 6 GB of memory                         |
| Triggers         | Airflow assets                          | Fixed times for every step                         | No step runs on incomplete data                    |
| Transformation   | dbt Core in its own virtual environment | dbt in the Airflow environment                     | Avoids dependency conflicts                        |
| Warehouse        | PostgreSQL 16                           | Separate servers for metadata and data             | One server with two databases is sufficient        |
| PDF extraction   | pdfplumber                              | OCR                                                | The reports contain a real text layer              |
| Website          | React and Vite, static files            | Streamlit with an online database                  | No server to maintain and no public database       |
| Publishing       | GitHub Git Data API                     | Git inside the container                           | Fewer parts, and a token limited to one repository |

## 7. Trade-offs

- The data is updated only while the local machine and Docker are running. This is acceptable because the source publishes at most weekly.
- The warehouse exists on one machine. It can be rebuilt from the sources, provided that they are online.
- Branch protection is not enabled. A failed CI run is reported but does not block a push.

## Related documents

- [README](../README.md): installation, first load and commands
- [Risk methodology](risk-methodology.md): how the risk level is calculated and validated
- [Full documentation (PDF)](DengueWatch%20LK%20Documentation.pdf): complete project documentation
