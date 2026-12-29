# Data model

This document describes the `warehouse` database of DengueWatch LK: its layers, tables, columns, keys and tests.

The raw tables are created and filled by Airflow. All other objects are created by dbt from the code in `dbt/` and can be rebuilt from the raw tables at any time.

## 1. Layers

| Schema | Purpose | Objects | Created by |
| --- | --- | --- | --- |
| `raw` | Source data as received, and logs | 5 tables | Airflow |
| `seeds` | Reference data from CSV files | 2 tables | dbt |
| `staging` | Clean names and dates, one row per source row | 3 views | dbt |
| `intermediate` | Normal range and rainfall comparison | 2 tables | dbt |
| `marts` | Final tables for the website export | 3 tables | dbt |
| `analysis` | Validation of the risk method | 2 tables, 1 view | dbt, run by hand |

The macro `generate_schema_name` gives the schemas these exact names, without a prefix.

## 2. Entity relationships

```mermaid
erDiagram
    raw_districts["raw.districts"] {
        text district PK
        text province
        numeric latitude
        numeric longitude
    }
    raw_weather["raw.weather_daily"] {
        text district PK
        date day PK
        numeric rain_mm
        numeric temp_mean_c
    }
    raw_dengue["raw.dengue_weekly"] {
        text source PK
        int year PK
        int week PK
        text district PK
        int cases
    }
    aliases["seeds.region_aliases"] {
        text source_name PK
        text district
    }
    dim["marts.dim_districts"] {
        text district PK
        text province
        numeric latitude
        numeric longitude
    }
    fct["marts.fct_district_week"] {
        text district PK
        date week_start PK
        bigint cases
        numeric rain_mm_week
    }
    risk["marts.fct_district_week_risk"] {
        text district PK
        date week_start PK
        numeric cases_2w_avg
        text risk_level
    }

    raw_districts ||--o{ raw_weather : "has daily weather"
    raw_districts ||--|| dim : "is copied to"
    aliases ||--o{ raw_dengue : "maps region names of"
    raw_dengue }|--o| fct : "is summed in"
    dim ||--o{ fct : "has weeks"
    fct ||--|| risk : "is rated in"
```

The diagram shows the most important columns. Only the raw tables have primary keys in the database. For the tables built by dbt, `PK` marks the columns that identify a row. The database has no foreign keys. dbt tests check the relationships instead.

## 3. Lineage

```mermaid
flowchart LR
    rd[("raw.districts")] --> sd["stg_districts"] --> dd["dim_districts"]
    rw[("raw.weather_daily")] --> sw["stg_weather_daily"]
    rc[("raw.dengue_weekly")] --> sc["stg_dengue_weekly"]
    ra[["region_aliases"]] --> sc
    sc --> f["fct_district_week"]
    sw --> f
    f --> ec["int_endemic_channel"]
    f --> rain["int_rain_alarm"]
    sw --> rain
    ec --> r["fct_district_week_risk"]
    rain --> r
    f --> r
```

Models used only for analysis are described in section 8.

## 4. Raw layer

Tables are written with upserts on their primary key. `loaded_at` contains the time of the last write.

### `raw.districts`

One row per district. Primary key: `district`.

| Column | Type | Description |
| --- | --- | --- |
| `district` | text | Official district name |
| `province` | text | Province |
| `latitude`, `longitude` | numeric | Approximate position of the main town |
| `loaded_at` | timestamptz | Time of the last write |

### `raw.weather_daily`

One row per district and day from 1 January 2010. Primary key: `district`, `day`.

| Column | Type | Description |
| --- | --- | --- |
| `district` | text | District name |
| `day` | date | Day in the `Asia/Colombo` time zone |
| `precipitation_mm`, `rain_mm` | numeric | Daily totals in millimetres |
| `temp_mean_c`, `temp_max_c`, `temp_min_c` | numeric | Daily temperatures in °C |
| `source` | text | `open-meteo` |
| `loaded_at` | timestamptz | Time of the last write |

### `raw.dengue_weekly`

One row per source, week and health region. Primary key: `source`, `year`, `week`, `district`.

| Column | Type | Description |
| --- | --- | --- |
| `source` | text | `denguedatahub` (2006–2025) or `epid_wer` (reports from 2026) |
| `year`, `week` | integer | Year and week number given by the source |
| `start_date`, `end_date` | text | Dates as written by the source, in two different formats |
| `district` | text | Health region in its original spelling, for example `NuwaraEliya` |
| `cases` | integer | Reported cases in the week |
| `source_file` | text | Name of the file that contained the row |
| `loaded_at` | timestamptz | Time of the last write |

### `raw.wer_files`

One row per downloaded report. Primary key: `year`, `number`. Used to find new reports.

| Column | Type | Description |
| --- | --- | --- |
| `year`, `volume`, `number` | integer | Year, volume and number of the report |
| `url`, `file_path` | text | Origin and local path of the PDF file |
| `size_bytes` | integer | File size |
| `downloaded_at` | timestamptz | Time of the download |

### `raw.source_checks`

One row per check of the report website. This table is a log without a primary key.

| Column | Type | Description |
| --- | --- | --- |
| `checked_at` | timestamptz | Time of the check |
| `source` | text | `epid_wer` |
| `http_status` | integer | Last HTTP status, empty if there was no connection |
| `available` | boolean | Whether the page could be read |
| `reports_found` | integer | Number of matching reports on the page |
| `note` | text | `ok` or the reason for the problem |

## 5. Seeds

| Table | Rows | Columns | Use |
| --- | --- | --- | --- |
| `seeds.region_aliases` | 32 | `source_name`, `district` | Maps every known spelling and health region to one of the 25 districts |
| `seeds.ndcu_checkpoints` | 4 | `as_of_date`, `total_cases_ytd`, `source_name`, `source_url` | National totals for the independent check |

A new spelling is added as one line in `dbt/seeds/region_aliases.csv`. An unknown spelling results in an empty district, which fails a dbt test and stops the update.

## 6. Staging and intermediate layers

| Model | One row per | Purpose |
| --- | --- | --- |
| `stg_districts` | District | Selects the district columns |
| `stg_weather_daily` | District and day | Selects the weather columns |
| `stg_dengue_weekly` | Source, week and health region | Converts both date formats to `week_start` and `week_end`, keeps the original name as `region` and adds the official `district` |
| `int_endemic_channel` | District and week | Calculates the 2-week average, the normal range and `situation_level` |
| `int_rain_alarm` | District and week | Compares the rainfall of 7 to 11 weeks earlier with the 75th percentile of the same season |

`int_rain_alarm` contains only weeks with complete weather for the whole 35-day period.

## 7. Marts

### `marts.dim_districts`

One row per district, with `district`, `province`, `latitude` and `longitude`.

### `marts.fct_district_week`

One row per district and week. The first week starts on 30 January 2010, so that four weeks of earlier weather are available for every row.

| Column | Type | Description |
| --- | --- | --- |
| `district` | text | Official district name |
| `year`, `week` | integer | Year and week number given by the source |
| `week_start`, `week_end` | date | First and last day of the week |
| `cases` | bigint | Reported cases. Health regions are added up, so Ampara includes Kalmunai |
| `source` | text | Source of the row. The official reports have priority if both sources contain the same week |
| `rain_mm_week` | numeric | Rainfall during the week |
| `rain_mm_prev_4w` | numeric | Rainfall in the 28 days before the week |
| `temp_mean_c_week` | numeric | Mean temperature of the week |
| `weather_days` | bigint | Days with weather data. A complete week has 7 |

### `marts.fct_district_week_risk`

One row per district and week, with the final risk level. This table is the source of the website export.

| Column | Type | Description |
| --- | --- | --- |
| `district`, `year`, `week_start`, `week_end` | text, integer, date, date | District and week |
| `cases` | bigint | Reported cases in the week |
| `cases_2w_avg` | numeric | Average of this week and the week before. After a gap in the data, this week only |
| `baseline_median` | numeric | Normal level: median of the same season in the previous five years |
| `baseline_p75` | numeric | Upper edge of normal: 75th percentile of the same values |
| `times_normal` | numeric | `cases_2w_avg` divided by `baseline_median`, empty if the median is 0 |
| `situation_level` | text | Level of this week alone: `Low`, `Moderate`, `High` or `Insufficient history` |
| `prev_situation_level`, `prev_week_start` | text, date | Level and start date of the previous row of the district |
| `high_persistent` | boolean | Whether this week and the week before are both `High` |
| `risk_level` | text | Final level: `Low`, `Watch`, `High` or `Insufficient history` |
| `risk_reason` | text | Short explanation, empty if there is nothing to report |
| `rain_mm_week`, `rain_mm_prev_4w`, `temp_mean_c_week` | numeric | Weather columns from `fct_district_week` |
| `rain_mm_lag_window` | numeric | Rainfall 7 to 11 weeks earlier |
| `rain_baseline_p75` | numeric | 75th percentile of this rainfall in the same season |
| `rain_alarm` | boolean | Whether the rainfall was above this value, empty if it cannot be judged. It does not change `risk_level` |

The rules are explained in [Risk methodology](risk-methodology.md).

## 8. Analysis models

These models have the tag `analysis` and are excluded from the daily build.

| Model | Purpose |
| --- | --- |
| `rain_lag_correlation` | Correlation between rainfall and cases for delays of 0 to 12 weeks |
| `rain_alarm_backtest` | Usefulness of the rain alarm on past data |
| `ndcu_crosscheck` | Comparison with totals of the National Dengue Control Unit |

```bash
docker exec denguewatch-airflow dbt build --select tag:analysis
```

## 9. Settings

The settings of the risk method are variables in `dbt/dbt_project.yml`.

| Variable | Value | Meaning |
| --- | --- | --- |
| `baseline_years` | 5 | Number of past years in the normal range |
| `min_baseline_values` | 10 | Past values needed to judge a week |
| `min_cases_for_alert` | 10 | Minimum 2-week average for a level above `Low` |
| `rain_lag_min_weeks` | 7 | Start of the rainfall period, in weeks before |
| `rain_lag_max_weeks` | 11 | End of the rainfall period, in weeks before |

## 10. Data tests

The daily build contains 31 data tests.

| Type | Tests | Checks |
| --- | --- | --- |
| `not_null` | 19 | Required columns have a value |
| `unique` | 3 | District names appear once in the district tables |
| `relationships` | 3 | Every district exists in the list of 25 districts |
| `accepted_values` | 2 | `situation_level` and `risk_level` contain only known levels |
| Custom tests in `dbt/tests/` | 4 | See below |

| Custom test | Severity | Fails if |
| --- | --- | --- |
| `assert_no_negative_cases` | Error | A case count is negative |
| `assert_one_row_per_district_week` | Error | A district has two rows for the same week |
| `assert_weeks_are_7_days` | Warning | A week from 2010 onwards is not seven days long |
| `assert_full_weather_week` | Warning | A week has fewer than seven days of weather |

An error stops the export. A warning is shown in the log only.

## Related documents

- [Architecture](architecture.md): containers, data flow and deployment
- [Pipeline](pipeline.md): the DAGs that fill and build these tables
- [Risk methodology](risk-methodology.md): how the risk level is calculated and validated