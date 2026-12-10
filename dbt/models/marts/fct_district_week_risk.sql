with ec as (
    select * from {{ ref('int_endemic_channel') }}
),

ra as (
    select * from {{ ref('int_rain_alarm') }}
),

f as (
    select district, week_start, rain_mm_week, rain_mm_prev_4w, temp_mean_c_week
    from {{ ref('fct_district_week') }}
),

joined as (
    select
        ec.district,
        ec.year,
        ec.week_start,
        ec.week_end,
        ec.cases,
        ec.cases_2w_avg,
        ec.baseline_median,
        ec.baseline_p75,
        ec.times_normal,
        ec.situation_level,
        f.rain_mm_week,
        f.rain_mm_prev_4w,
        f.temp_mean_c_week,
        ra.rain_mm_lag_window,
        ra.rain_baseline_p75,
        ra.rain_alarm,
        -- what was the situation LAST week? (for the persistence rule)
        lag(ec.situation_level) over (partition by ec.district order by ec.week_start) as prev_situation_level,
        lag(ec.week_start)      over (partition by ec.district order by ec.week_start) as prev_week_start
    from ec
    left join ra on ra.district = ec.district and ra.week_start = ec.week_start
    left join f  on f.district  = ec.district and f.week_start  = ec.week_start
),

flagged as (
    select
        *,
        (situation_level = 'High'
         and prev_situation_level = 'High'
         and week_start - prev_week_start <= 8) as high_persistent   -- 2 consecutive weeks
    from joined
)

select
    *,
    case
        when situation_level = 'Insufficient history'      then 'Insufficient history'
        when high_persistent                                then 'High'
        when situation_level in ('High', 'Moderate')        then 'Watch'
        else 'Low'
    end as risk_level,

    -- plain-English reason for the dashboard
    nullif(concat_ws('; ',
        case when high_persistent                then '2-week average well above normal for 2+ weeks'
             when situation_level = 'High'       then '2-week average well above normal'
             when situation_level = 'Moderate'   then '2-week average above normal'
        end,
        case when rain_alarm then 'heavy rain 7–11 weeks ago' end
    ), '') as risk_reason
from flagged