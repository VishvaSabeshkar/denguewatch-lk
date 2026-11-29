with weeks as (
    select district, year, week_start, week_end, cases
    from {{ ref('fct_district_week') }}
),

years_back as (
    select generate_series(1, {{ var('baseline_years') }}) as y
),

baseline_values as (
    -- for each week, collect the matching weeks from each of the previous N years
    select
        t.district,
        t.week_start,
        b.cases as past_cases
    from weeks t
    cross join years_back yb
    join weeks b
        on  b.district = t.district
        and b.week_start between (t.week_start - make_interval(years => yb.y))::date - 10
                             and (t.week_start - make_interval(years => yb.y))::date + 10
),

baseline as (
    select
        district,
        week_start,
        count(*)                                                     as baseline_n,
        percentile_cont(0.5)  within group (order by past_cases)     as baseline_median,
        percentile_cont(0.75) within group (order by past_cases)     as baseline_p75
    from baseline_values
    group by 1, 2
)

select
    w.district,
    w.year,
    w.week_start,
    w.week_end,
    w.cases,
    b.baseline_n,
    round(b.baseline_median::numeric, 1)  as baseline_median,
    round(b.baseline_p75::numeric, 1)     as baseline_p75,

    -- "x times normal" for the dashboard (NULL when normal is 0)
    round((w.cases / nullif(b.baseline_median, 0))::numeric, 2) as times_normal,

    case
        when coalesce(b.baseline_n, 0) < {{ var('min_baseline_values') }} then 'Insufficient history'
        when w.cases < {{ var('min_cases_for_alert') }}                    then 'Low'  -- too few cases to call it unusual
        when w.cases > b.baseline_p75                                      then 'High'
        when w.cases > b.baseline_median                                   then 'Moderate'
        else 'Low'
    end as situation_level

from weeks w
left join baseline b
    on b.district = w.district and b.week_start = w.week_start