# Data quality

This document describes how DengueWatch LK checks its data, which problems were found in the official reports, and how the results compare with an independent source.

Checks take place at every stage of the pipeline. A failed check stops the following stages, so the website keeps the last correct data.

## 1. Checks by stage

| Stage | Check | If it fails |
| --- | --- | --- |
| Districts | The CSV file contains exactly 25 districts | The load stops |
| Weather | All 25 districts returned data | Nothing is saved |
| Historical cases | At least 25,000 rows, 26 region names, no negative counts | The task fails. It does not block dbt |
| Report download | The file starts with `%PDF` | The download is retried up to three times |
| Report parsing | See section 2 | The load stops |
| Report load | Rows, regions, weeks and cases in the database match the parsed data | dbt does not start |
| Transformation | 31 dbt data tests, of which two only give a warning | The export does not start |
| Export | `latest.json` contains exactly 25 districts | The export stops |
| Publishing | Four files, valid JSON, 25 districts | No commit is made |

The dbt tests are listed in [Data model](data-model.md#10-data-tests).

## 2. Validation of weekly reports

The disease table is printed sideways in the PDF file. The parser rebuilds each row from the position of its characters. The file has a real text layer, so no text recognition is needed.

```mermaid
flowchart TD
    pdf["Weekly report (PDF)"] --> title{"Table found by<br/>its full title?"}
    title -- no --> stop["Load stops,<br/>nothing is saved"]
    title -- yes --> week{"Week number and<br/>end date agree?"}
    week -- no --> stop
    week -- yes --> rows{"26 regions and the<br/>national total present?"}
    rows -- no --> stop
    rows -- yes --> sums{"Regions add up to<br/>the national total?"}
    sums -- no --> stop
    sums -- yes --> copy{"Same numbers as the<br/>week before in all regions?"}
    copy -- yes --> skip["Week is left out"]
    copy -- no --> save["Week is saved"]
```

| Rule | Detail |
| --- | --- |
| Table title | The table is found by the title "Distribution of Notified Diseases". Other articles in a report can also contain a "Table 1" |
| Week | The week number comes from the title and the year from the volume number. The typed end date must agree. A wrong year alone gives a warning |
| Region names | Names must match exactly, be a known misspelling, or be a clearly unique beginning of a name. Similar names are never guessed, because Matale and Matara are different districts |
| Numbers | A row needs at least 20 numbers. The two dengue columns must contain whole numbers |
| Totals | The regions must add up to the national row for both the weekly and the year-to-date column |
| Copied weeks | A week is left out if all 26 regions repeat the case numbers of the week before. The check also works across New Year |

Weeks before 2026 are skipped, because they come from the historical dataset.

### Region growth check

The script `scripts/check_region_growth.py` checks that the year-to-date value of each region grows by exactly its weekly value. It is run by hand and is not part of the load:

```bash
docker exec denguewatch-airflow python /opt/airflow/scripts/check_region_growth.py
```

In the check of 10 December 2026, no region had a difference in any loaded week.

## 3. Source availability

Each check of the report website is saved in `raw.source_checks` with the time, the HTTP status and the number of reports found. An outage does not count as an error. The behaviour is described in [Pipeline](pipeline.md#download_wer_pdfs).

The website was offline at every check between 11 and 19 December 2026, with HTTP 403 and 500 responses and a bandwidth limit message.

## 4. Known issues in the source data

### Reports of 2026

| Issue | Where | Handling |
| --- | --- | --- |
| Copied week: all 26 regions repeat the week before, and the year-to-date total includes the copy | Report 27, week of 22 June 2026 | Left out. The real numbers are unknown |
| Cases reported in batches, so weekly counts alternate between very low and very high | Several districts, August to September 2026 | The risk level uses a 2-week average |
| Wrong year in the table title | Reports 2 and 3 | Accepted with a warning |
| Change from Saturday–Friday to Monday–Sunday weeks | Report 1 | Skipped |
| Misspelled or shortened names | Reports 3, 4 and 8 | Known misspellings and unique beginnings are accepted |
| Empty cells and decimal values outside the dengue columns | Reports 8 and 27 | Accepted, because the dengue columns and totals are complete |

An example of batch reporting, in cases per week:

| Week starting | 17 Aug | 24 Aug | 31 Aug | 7 Sep | 14 Sep | 21 Sep |
| --- | --- | --- | --- | --- | --- | --- |
| Colombo | 466 | 200 | 186 | 11 | 266 | 11 |
| Matale | 11 | 7 | 4 | 139 | 20 | 230 |

The year-to-date values show the same pattern, so the numbers were read correctly. The most likely cause is the time of reporting.

### Historical data

| Issue | Handling |
| --- | --- |
| Different spellings, for example `Hambanthota` and `NuwaraEliya` | Mapped in `region_aliases.csv` |
| The health region Kalmunai is reported separately | Added to Ampara |
| Two weeks in 2009 with wrong dates | Outside the analysis period, which starts in 2010 |
| 2023 contains only 51 weeks | Accepted |
| Weekly counts are provisional. The total for 2017 is 174,687, about 94% of the final 186,101 | Stated as a limitation |

### Missing weeks

- 20 to 28 December 2025, between the two sources
- The week of 22 June 2026, which was copied in the source

## 5. Loaded data

| Measure | Value |
| --- | --- |
| Reports downloaded for 2026 | 40 |
| Reports parsed | 39 |
| Weeks loaded | 38, from 29 December 2025 to 27 September 2026 |
| Rows loaded | 988 (38 weeks × 26 regions) |
| Cases loaded | 90,446 |

The number of cases equals the published year-to-date total of 96,274 minus the 5,828 cases of the copied week.

## 6. Independent check

The National Dengue Control Unit (NDCU) counts cases in a separate system. Four of its totals, published in news reports with an exact date, are compared with the loaded data.

| Date (2026) | NDCU | Loaded | Difference |
| --- | --- | --- | --- |
| 11 May | 27,754 | 27,490 | −1.0% |
| 5 June | 36,168 | 33,246 | −8.1% |
| 12 July | 68,672 | 60,520 | −11.9% |
| 19 July | 76,044 | 67,690 | −11.0% |

- **11 May:** the two systems nearly agree.
- **5 June:** the date is in the middle of a week. The last complete week in the data ends on 31 May.
- **July:** the copied week is missing. With its 5,828 cases, the difference would be about 3%.

Cases did occur in the missing week, so the loaded total for 2026 is too low by one week.

The totals and their sources are in `dbt/seeds/ndcu_checkpoints.csv`. The comparison is calculated by `analysis.ndcu_crosscheck`.

## Related documents

- [Pipeline](pipeline.md): behaviour of each DAG after a failed check
- [Data model](data-model.md): tables, columns and dbt tests
- [Risk methodology](risk-methodology.md): use of the 2-week average
- [Testing](testing.md): tests of the parser and the pipeline code