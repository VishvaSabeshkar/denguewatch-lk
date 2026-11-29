{% set lag_start_days = var('rain_lag_max_weeks') * 7 %}       {# 77 days before #}
{% set lag_end_days   = var('rain_lag_min_weeks') * 7 - 6 %}   {# 43 days before #}
{% set window_days    = lag_start_days - lag_end_days + 1 %}   {# 35 days #}

with weeks as (
    select district, week_start
    from {{ ref('fct_district_week') }}
),

rain_lag as (
    -- total rain in the lag window for every district-week
    select
        w.district,
        w.week_start,
        sum(d.rain_mm)  as rain_mm_lag_window,
        count(d.day)    as rain_days
    from weeks w
    join {{ ref('stg_weather_daily') }} d
        on  d.district = w.district
        and d.day between w.week_start - {{ lag_start_days }}
                      and w.week_start - {{ lag_end_days }}
    group by 1, 2
),

complete as (
    -- only windows with all 35 days of weather
    select * from rain_lag where rain_days = {{ window_days }}
),

years_back as (
    select generate_series(1, {{ var('baseline_years') }}) as y
),

baseline_values as (
    -- same district, same time of year (±10 days), previous N years
    select
        t.district,
        t.week_start,
        b.rain_mm_lag_window as past_rain
    from complete t
    cross join years_back yb
    join complete b
        on  b.district = t.district
        and b.week_start between (t.week_start - make_interval(years => yb.y))::date - 10
                             and (t.week_start - make_interval(years => yb.y))::date + 10
),

baseline as (
    select
        district,
        week_start,
        count(*) as rain_baseline_n,
        percentile_cont(0.75) within group (order by past_rain) as rain_baseline_p75
    from baseline_values
    group by 1, 2
)

select
    c.district,
    c.week_start,
    round(c.rain_mm_lag_window::numeric, 1)   as rain_mm_lag_window,
    b.rain_baseline_n,
    round(b.rain_baseline_p75::numeric, 1)    as rain_baseline_p75,
    case
        when coalesce(b.rain_baseline_n, 0) < {{ var('min_baseline_values') }} then null  -- can't judge yet
        else c.rain_mm_lag_window > b.rain_baseline_p75
    end as rain_alarm
from complete c
left join baseline b
    on b.district = c.district and b.week_start = c.week_start