{{ config(materialized='table', schema='analysis', tags=['analysis']) }}

with weeks as (
    select district, week_start, cases
    from {{ ref('fct_district_week') }}
    where week_start >= date '2010-04-01'   -- need 12 weeks of rain history before each week
),

lags as (
    select generate_series(0, 12) as lag_weeks
),

lagged as (
    -- rain in the 7-day week that was `lag_weeks` before this week
    select
        w.district,
        w.week_start,
        w.cases,
        l.lag_weeks,
        sum(d.rain_mm) as rain_mm
    from weeks w
    cross join lags l
    join {{ ref('stg_weather_daily') }} d
        on  d.district = w.district
        and d.day between w.week_start - 7 * l.lag_weeks
                      and w.week_start - 7 * l.lag_weeks + 6
    group by 1, 2, 3, 4
),

ranked as (
    -- Spearman = normal correlation computed on RANKS instead of raw values
    select
        district,
        lag_weeks,
        rank() over (partition by district, lag_weeks order by cases)   as r_cases,
        rank() over (partition by district, lag_weeks order by rain_mm) as r_rain
    from lagged
),

per_district as (
    select district, lag_weeks, corr(r_cases, r_rain) as spearman
    from ranked
    group by 1, 2
)

select
    lag_weeks,
    round(percentile_cont(0.5) within group (order by spearman)::numeric, 3) as median_spearman,
    round(min(spearman)::numeric, 3) as weakest_district,
    round(max(spearman)::numeric, 3) as strongest_district,
    count(*) as districts
from per_district
group by lag_weeks
order by lag_weeks