# Risk methodology

This document describes how DengueWatch LK assigns a weekly risk level (**Low**, **Watch** or **High**) to each of Sri Lanka's 25 districts, the research it is based on, and how it was validated.

The output is a risk signal derived from provisional surveillance data. It is not a forecast or a diagnosis.

## 1. Input

The model reads `marts.fct_district_week`: one row per district per week from 2010, containing reported dengue cases (health regions summed into districts), weekly rainfall, rainfall over the previous four weeks and mean temperature.

## 2. Methods considered

| Method | Summary | Assessment |
| --- | --- | --- |
| **Endemic channel** (Bortman, 1999) | Normal range for each week of the year from recent years; zones for safety, warning and epidemic | Widely used for dengue surveillance; noisier where case counts are low |
| **Mean + 2 SD** (control-chart style) | Seasonal mean plus two standard deviations | The 2 SD cut-off is often arbitrary; outliers inflate both mean and SD |
| **75th percentile threshold** (Puerto Rico) | Alert when cases exceed the historical 75th percentile | Best match to past epidemic classifications, balancing false alarms and missed outbreaks |
| **WHO EWARS** | Outbreak indicator (cases) combined with alarm indicators (rainfall, temperature) at district level | Motivates testing rainfall as a secondary signal |

Sri Lankan studies place the rainfall–dengue delay at 6–10 weeks (Kalutara), 5–7 weeks (Kandy) and 1–5 weeks (Colombo); a quarter of 2017's cases were reported five weeks after the southwest monsoon began.

## 3. Method

### 3.1 Baseline (endemic channel)

For each district and week, the baseline is built from **the same district, at the same time of year (±10 days), over the previous five years** (about 15 values):

- **median** = normal level;
- **75th percentile** = upper edge of normal.

Each district is compared only with itself, so population data is not needed and large and small districts are not compared directly.

**Why the median:** weekly counts are right-skewed. A single epidemic year inflates a mean (and its standard deviation) for every baseline that includes it, which can hide the next outbreak. Example for one week over five years: 20, 22, 24, 25, 120. The mean is 42.2, so a current value of 40 would look normal; the median is 24, so 40 is correctly flagged as well above normal.

### 3.2 Signal: two-week average

The compared value is `cases_2w_avg`, the average of this week and the previous week (this week alone if the previous week is missing). The baseline is computed from two-week averages as well, so a smoothed value is never compared with a spiky baseline.

This was introduced after some districts were found to report in batches, alternating between very low and very high weeks (see section 6).

### 3.3 Levels

| Level | Rule |
| --- | --- |
| **High** | Above the 75th percentile for **two consecutive weeks**, with at least 10 cases |
| **Watch** | Above the median, with at least 10 cases |
| **Low** | Otherwise |
| Insufficient history | Fewer than 10 baseline values (2010–2013) |

The 10-case floor prevents noise in low-incidence districts (for example, 3 cases against a normal of 1). All thresholds are dbt variables in `dbt_project.yml` (`baseline_years`, `min_cases_for_alert`, `min_baseline_values`, `rain_lag_min_weeks`, `rain_lag_max_weeks`).

The levels are decided in this order:

```mermaid
flowchart TD
    start["One district, one week"] --> hist{"At least 10<br/>baseline values?"}
    hist -- no --> ih["Insufficient history"]
    hist -- yes --> floor{"2-week average<br/>at least 10 cases?"}
    floor -- no --> low["Low"]
    floor -- yes --> med{"Above the median?"}
    med -- no --> low
    med -- yes --> p75{"Above the<br/>75th percentile?"}
    p75 -- no --> watch["Watch"]
    p75 -- yes --> prev{"Did the week before also<br/>pass all of these checks?"}
    prev -- no --> watch
    prev -- yes --> high["High"]
```

### 3.4 Rainfall context

Rainfall 7–11 weeks earlier is compared with the district's own seasonal 75th percentile. It is recorded as context and **does not change the risk level** (see section 5.3).

## 4. Choosing the rainfall lag

Spearman rank correlation between weekly cases and rainfall 0–12 weeks earlier was computed per district (2010–2025), then summarised as the median across the 25 districts. Ranks were used so that epidemic weeks could not dominate the result.

| Lag (weeks) | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | **9** | 10 | 11 | 12 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Median Spearman | −0.001 | 0.025 | 0.055 | 0.067 | 0.088 | 0.132 | 0.147 | 0.170 | 0.178 | **0.188** | 0.175 | 0.177 | 0.145 |

- No association at lag 0; the association peaks at 9 weeks with a plateau from 7 to 11 weeks.
- Every district is positive at lags 5–9.
- The window was set to **7–11 weeks** (lags within 10% of the peak).
- The association is weak (about 0.19) and partly reflects shared seasonality.

Model: `analysis.rain_lag_correlation`.

## 5. Validation

### 5.1 Epidemic and quiet years

Share of district-weeks by level (current method):

| Year | High % | Watch % | Low % |
| --- | --- | --- | --- |
| 2015 | 11.3 | 12.0 | 76.7 |
| 2016 | 25.3 | 18.5 | 56.2 |
| **2017** (national epidemic) | **82.6** | 3.5 | 13.9 |
| 2018 | 36.5 | 23.8 | 39.7 |
| 2019 | 40.3 | 23.2 | 36.5 |
| 2020 | 14.5 | 4.8 | 80.7 |
| 2021 | 1.6 | 5.0 | 93.4 |
| 2022 | 8.2 | 27.6 | 64.2 |
| 2023 | 39.3 | 23.6 | 37.1 |
| 2024 | 21.6 | 27.5 | 50.8 |
| 2025 | 19.3 | 29.2 | 51.5 |
| 2026 (to Sep) | 45.2 | 25.2 | 29.7 |

The 2017 epidemic is detected without being labelled in advance; quiet years remain predominantly Low.

### 5.2 Tuning

An earlier version let the rainfall signal raise a district to Watch on its own and applied the case floor only to High. It labelled 40–57% of district-weeks as Watch in ordinary years. Making rainfall context-only and applying the floor to Watch reduced Watch to 7–33% while keeping the 2017 epidemic predominantly High.

### 5.3 Rainfall backtest (2015–2025)

| Measure | Result |
| --- | --- |
| District-weeks evaluated | 14,325 |
| High when rainfall signal ON / OFF | 31.1% / 20.6% |
| Relative risk | 1.51 |
| Signal ON at the first week of an outbreak | 35.2% (494 outbreak starts) |
| Signal ON overall | 33.5% |

High weeks are more likely after unusually heavy rain, but the signal is barely more frequent at outbreak onset than at any other time, so it provides no useful lead time. It is therefore kept as context. This backtest predates the two-week average and has not been re-run.

Model: `analysis.rain_alarm_backtest`.

### 5.4 Two-week average acceptance criteria

Criteria were fixed before evaluating the change:

| Criterion | Target | Result |
| --- | --- | --- |
| 2017 epidemic detected | High ≥ 70% | 82.6% |
| Quiet years remain quiet | Low ≥ 70% in 2015, 2020, 2021 | 76.7%, 80.7%, 93.4% |
| Batch-gap week handled | Colombo, week of 21 Sep 2026, not Low | Watch (2-week average 138.5 vs normal 81.5) |

## 6. 2026 data findings

2026 data is extracted from the Weekly Epidemiological Reports (Vol 53, reports 1–40). Validation results:

- 39 of 40 reports parsed; report 1 covers the last week of 2025 under the previous week convention and is excluded.
- Every region's year-to-date value grows by exactly its weekly value in all 38 loaded weeks.
- **Duplicated week:** the week of 22 June 2026 (report 27) is identical to the previous week in all 26 regions and is excluded. 38 weeks are loaded (2025-12-29 to 2026-09-21), 90,446 cases.
- **Batch reporting:** several districts alternate between very low and very high weeks (for example, Colombo 466, 200, 186, 11, 266, 11 from 17 August). Internal consistency checks pass, so the pattern reflects reporting timing rather than extraction errors. The two-week average addresses it, at the cost of up to one week of delay.

Loaded totals agree with National Dengue Control Unit year-to-date figures within 1% before late June; the later gap corresponds to the excluded week.

## 7. Limitations

- Weekly counts are provisional; the 2017 weekly total (174,687) is about 94% of the final official figure (186,101).
- Health regions do not map exactly to districts (Kalmunai is merged into Ampara).
- Weather is taken at one point per district (the main town).
- Rainfall and dengue share monsoon seasonality; correlation is not causation.
- Known gaps: 20–28 December 2025 and the week of 22 June 2026.

## References

- Umaña et al. (2026). Endemic channel parametrization in dengue surveillance. JMIR Public Health and Surveillance. https://publichealth.jmir.org/2026/1/e79914
- Endemic channel example, Acta Tropica (2017). https://pmc.ncbi.nlm.nih.gov/articles/PMC6295316/figure/F1
- Outbreak definitions and the 2 SD threshold. https://pmc.ncbi.nlm.nih.gov/articles/PMC4429239
- Alarm variables for dengue outbreaks, PLoS One (2016). https://archive.lstmed.ac.uk/5955/1/PLoS_One_11_6_e0157971_Alarm%20variables%20for%20dengue%20outbreaks.PDF
- Dengue epidemic alert thresholds, Puerto Rico. https://www.networkscienceinstitute.org/publications/dengue-epidemic-alert-thresholds-for-surveillance-and-decision-making-in-puerto-rico-development-and-prospective-application-of-an-early-warning-system-using-routine-surveillance-data
- EWARS for dengue, recent advancements. https://pmc.ncbi.nlm.nih.gov/articles/PMC5935393
- EWARS-csd validation in Colombia, Frontiers in Public Health (2024). https://www.frontiersin.org/articles/10.3389/fpubh.2024.1323618/full
- Liyanage et al. (2016). Weather, ENSO and dengue in Kalutara. https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5129297/
- Dengue and weather in Kandy, 2003–2012. https://www.ncbi.nlm.nih.gov/pmc/articles/PMC4581090/
- Talagala. Climatic factors and dengue in Colombo. https://riviste.unimi.it/index.php/ebph/article/download/17750/15580/53098
- Tissera et al. (2020). Severe dengue epidemic, Sri Lanka, 2017. https://wwwnc.cdc.gov/eid/article/26/4/pdfs/19-0435.pdf
- Epidemiology Unit, Weekly Epidemiological Reports. https://www.epid.gov.lk/weekly-epidemiological-report/weekly-epidemiological-report