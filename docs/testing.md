# Testing

This document describes the automated tests of DengueWatch LK, how to run them, and the checks in GitHub Actions.

## 1. Overview

| Type | Tool | Number | What is tested | When |
| --- | --- | --- | --- | --- |
| Code tests | pytest | 81 | Parser, download selection, publishing, number conversion and DAG files | Every push |
| Data tests | dbt | 31 | Contents of the warehouse | Every dbt build |
| Lint | ruff | – | Errors such as undefined names and unused imports | Every push |
| Frontend build | TypeScript, Vite | – | Types and production build | Every push |

The website has no automated tests besides the type check and the build. The SQL models are tested with real data only, not with sample rows.

## 2. Code tests

The tests are in `tests/`. They need no database and no internet connection.

| File | Tests | What is tested |
| --- | --- | --- |
| `test_wer_parser.py` | 35 | Week and year rules, change of year, region names, table rows, totals, copied weeks and three real reports |
| `test_dag_integrity.py` | 20 | All nine DAGs load without errors, have tasks and carry the project tag |
| `test_download_wer_pdfs.py` | 9 | Selection of years and report links |
| `test_publish_dashboard.py` | 9 | File hashes equal those of Git. Missing files, invalid JSON and a wrong number of districts are rejected |
| `test_load_dengue_history.py` | 8 | Conversion of numbers such as `71.0`, empty cells and `NA` |

`conftest.py` adds the DAG folder to the import path.

Most parser tests replace the PDF file with sample lines, so that each error can be created on purpose. Three tests use real reports from `data/wer_pdfs/2026/`:

- Report 40 returns the known values for Colombo, Matale and Mannar.
- Report 27 is recognised as a copy of report 26.
- Report 1 is recognised as out of scope.

The PDF files are not in the repository. If they are missing, these three tests are skipped.

## 3. Running the tests

In the running Airflow container:

```powershell
docker exec denguewatch-airflow python -m pytest /opt/airflow/tests -q -p no:cacheprovider
```

Expected result: `81 passed`.

In a new container without network, as in GitHub Actions:

```powershell
docker run --rm --network none -v "${PWD}/airflow/dags:/opt/airflow/dags:ro" -v "${PWD}/tests:/opt/airflow/tests:ro" denguewatch-airflow:3.4.0 python -m pytest /opt/airflow/tests -q -p no:cacheprovider
```

Expected result: `78 passed, 3 skipped`.

Data tests, together with the models:

```powershell
docker exec denguewatch-airflow dbt build --exclude tag:analysis
```

The data tests are listed in [Data model](data-model.md#10-data-tests).

Frontend, in the folder `frontend`:

```powershell
npm ci
npm run build
```

## 4. Continuous integration

The workflow `.github/workflows/ci.yml` runs on every push and pull request to `main`. Commits that change only `frontend/public/data/` are skipped, because the pipeline has already checked the data.

```mermaid
flowchart LR
    push["Push or pull request"] --> lint["Lint<br/>ruff"]
    push --> pipe["Pipeline<br/>Docker build, pytest, dbt parse"]
    push --> front["Frontend<br/>npm ci, build"]
```

| Job | Steps |
| --- | --- |
| Lint | `ruff check` for `airflow/dags`, `tests` and `scripts` |
| Pipeline | Builds the Docker image, runs the code tests and checks the dbt project with `dbt parse` |
| Frontend | Installs the exact package versions, checks the types and builds the website |

- The code tests and `dbt parse` run without network access. This shows that they do not depend on a database or an outside service.
- The workflow has read-only access to the repository.
- A newer push cancels a run that is still in progress.

### Lint rules

`ruff` uses the rule groups `E4`, `E7`, `E9` and `F`. They find real errors and ignore pure style questions. The groups are named explicitly in the workflow and in `ruff.toml`, so a new ruff version does not change the result by adding rules.

## 5. Checks run by hand

| Script or command | Purpose |
| --- | --- |
| `scripts/test_wer_parser.py` | Reads all downloaded reports of 2026 and prints a summary. It is not a pytest file |
| `scripts/check_region_growth.py` | Compares weekly and year-to-date values for each region |
| `dbt build --select tag:analysis` | Repeats the validation of the risk method |

```powershell
docker exec denguewatch-airflow python /opt/airflow/scripts/test_wer_parser.py
docker exec denguewatch-airflow python /opt/airflow/scripts/check_region_growth.py
```

## Related documents

- [Data quality](data-quality.md): checks during a pipeline run
- [Data model](data-model.md): dbt data tests
- [Deployment](deployment.md): what happens after a push