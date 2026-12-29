# Operations

This document describes how to run DengueWatch LK after installation: the weekly routine, useful checks, and what to do when something fails. Installation and the first data load are described in the [README](../README.md#getting-started).

Commands are written for PowerShell and are run in the project folder.

## 1. Weekly routine

Schedules work only while Docker is running. Starting the pipeline once a week is enough, because new reports are weekly and each weather update covers seven days.

1. Start Docker Desktop and wait until the engine is running.
2. Start the containers:

   ```powershell
   docker compose up -d
   docker compose ps
   ```

3. After about one minute, check that all DAGs load without errors:

   ```powershell
   docker exec denguewatch-airflow airflow dags list-import-errors
   ```

4. Check for new reports:

   ```powershell
   docker exec denguewatch-airflow airflow dags trigger download_wer_pdfs
   ```

5. Follow the run at http://localhost:8080. The update is complete when `publish_dashboard` has finished, or when `download_wer_pdfs` ends without a new report.
6. Stop the containers:

   ```powershell
   docker compose stop
   ```

> [!WARNING]
> `docker compose down -v` deletes the database volume. Use `docker compose stop` instead.

## 2. Useful checks

Newest week in the warehouse:

```powershell
docker exec denguewatch-postgres psql -U dengue -d warehouse -c "SELECT max(week_end) FROM marts.fct_district_week_risk;"
```

Last checks of the report website:

```powershell
docker exec denguewatch-postgres psql -U dengue -d warehouse -c "SELECT * FROM raw.source_checks ORDER BY checked_at DESC LIMIT 5;"
```

Newest day of weather data:

```powershell
docker exec denguewatch-postgres psql -U dengue -d warehouse -c "SELECT max(day) FROM raw.weather_daily;"
```

Models and data tests:

```powershell
docker exec denguewatch-airflow dbt build --exclude tag:analysis
```

If `psql` shows a long result page by page, press `q` to close it.

## 3. Report website unavailable

No action is needed. The check is logged, the run ends without an error, and the next run tries again. The website keeps the last official week.

If the website opens in a browser but not in the pipeline, reports can be added by hand:

1. Save the English PDF file in `data/wer_pdfs/<year>/`.
2. Name it `wer_<year>_no_<number>.pdf` with a two-digit number, for example `wer_2026_no_41.pdf`.
3. Start the load:

   ```powershell
   docker exec denguewatch-airflow airflow dags trigger load_wer_dengue
   ```

The steps after the load start by themselves. The file is downloaded again once the website is available. This has no effect on the data.

## 4. Gap in the weather data

If the pipeline was off for more than seven days, start `backfill_weather_history` in the Airflow interface. The default values fill all gaps up to seven days ago, and `ingest_weather` covers the days after that. Complete years are skipped.

## 5. New year

`download_wer_pdfs` checks the reports of the current and the previous year, so no change is needed in January.

The first reports of a year cover the last weeks of the year before. This was tested with sample titles for 2027. The first real reports should be checked in the log of `load_wer_dengue`. If the source numbers its weeks differently, the load stops with an error and nothing is saved.

## 6. Troubleshooting

| Problem | Likely cause | Solution |
| --- | --- | --- |
| http://localhost:8080 does not open | Containers are not running or still starting | Run `docker compose up -d` and wait one minute |
| A DAG is missing | Import error, or the file was changed less than a minute ago | Run `airflow dags list-import-errors` in the container |
| A run stays queued | The DAG is paused | Run `airflow dags unpause <dag_id>` in the container |
| `load_wer_dengue` fails | A report has an unexpected layout, name or week | Read the error in the task log. It names the file and the reason. Correct the cause and trigger the DAG again |
| `transform_dbt` fails | A data test found a problem | Read the name of the failed test in the task log |
| `load_wer_dengue` fails with `Missing rows` | New misspelling of a region name in a report | Add it to `KNOWN_TYPOS` in `airflow/dags/denguewatch_lib/wer_parser.py` and trigger the DAG again |
| `publish_dashboard` fails with 401 | The token has expired | Renew it as described in [Deployment](deployment.md#github-token) |
| `publish_dashboard` fails with 403 | The token has read access only | Set the permission Contents to read and write |
| `publish_dashboard` fails with 404 | Wrong `GITHUB_REPO`, or the token has no access to the repository | Correct the value or the token |
| The website shows old data | No new report, no change in the data, or a failed deployment | Check the last commit on GitHub and the deployment in Vercel, then reload with Ctrl + F5 |
| HTTP 429 in the weather log | Request limit of the weather service | Wait. The task retries by itself |

A failed DAG does not affect the website. The recovery for each DAG is described in [Pipeline](pipeline.md#7-recovery-after-a-failure).

## 7. Regular tasks

| Task | When |
| --- | --- |
| Run the weekly routine | Weekly |
| Renew the GitHub token | Every 90 days, next around 10 March 2027 |
| Check the first reports of the new year | January |

## Related documents

- [Pipeline](pipeline.md): triggers, retries and recovery of each DAG
- [Deployment](deployment.md): publishing, token and website settings
- [Data quality](data-quality.md): meaning of the validation errors