{{ config(materialized='table', schema='analysis', tags=['analysis']) }}

with w as (
    select
        district,
        week_start,
        rain_alarm,
        (risk_level = 'High') as is_high,
        lag(risk_level) over (partition by district order by week_start) as prev_level
    from {{ ref('fct_district_week_risk') }}
    where year >= 2015
      and rain_alarm is not null
      and risk_level <> 'Insufficient history'
),

labelled as (
    select
        *,
        -- first High week of an outbreak (last week was not High)
        (is_high and coalesce(prev_level, '') <> 'High') as is_outbreak_start
    from w
)

select
    count(*)                                                        as weeks,
    sum(is_high::int)                                               as high_weeks,
    sum(rain_alarm::int)                                            as alarm_weeks,
    sum(is_outbreak_start::int)                                     as outbreak_starts,

    round(100 * avg(is_high::int), 1)                               as pct_high_overall,
    round(100 * avg(is_high::int) filter (where rain_alarm), 1)     as pct_high_when_alarm_on,
    round(100 * avg(is_high::int) filter (where not rain_alarm), 1) as pct_high_when_alarm_off,

    round(avg(is_high::int) filter (where rain_alarm)
          / nullif(avg(is_high::int) filter (where not rain_alarm), 0), 2)  as relative_risk,

    round(100 * avg(rain_alarm::int) filter (where is_high), 1)            as sensitivity_pct,
    round(100 * avg(rain_alarm::int) filter (where is_outbreak_start), 1)  as alarm_on_at_outbreak_start_pct,
    round(100 * avg(rain_alarm::int), 1)                                   as alarm_on_overall_pct
from labelled