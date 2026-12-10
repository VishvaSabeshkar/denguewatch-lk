-- Endemic channel on a 2-week average of cases.
-- Why: some districts report in batches (e.g. Colombo 11 -> 266 -> 11 in Sep 2026),
-- so a single week can be misleadingly low or high. Averaging this week + last week
-- evens that out. The baseline uses the same 2-week averages, so we compare like with like.

with weekly as (
    select
        district,
        year,
        week_start,
        week_end,
        cases,
        lag(cases)      over (partition by district order by week_start) as prev_cases,
        lag(week_start) over (partition by district order by week_start) as prev_week_start
    from {{ ref('fct_district_week') }}
),

weeks as (
    select
        district,
        year,
        week_start,
        week_end,
        cases,
        -- only average with last week if it really is the week before (no gap in the data)
        case
            when prev_cases is not null
             and week_start - prev_week_start <= 8
                then (cases + prev_cases) / 2.0
            else cases::numeric
        end as cases_2w_avg
    from weekly
),

years_back as (
    select generate_series(1, {{ var('baseline_years') }}) as y
),

baseline_values as (
    -- for each week, collect the matching weeks from each of the previous N years
    select
        t.district,
        t.week_start,
        b.cases_2w_avg as past_value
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
        count(*)                                                    as baseline_n,
        percentile_cont(0.5)  within group (order by past_value)    as baseline_median,
        percentile_cont(0.75) within group (order by past_value)    as baseline_p75
    from baseline_values
    group by 1, 2
)

select
    w.district,
    w.year,
    w.week_start,
    w.week_end,
    w.cases,                                              -- raw weekly count (for display)
    round(w.cases_2w_avg, 1)              as cases_2w_avg, -- the signal used for the label
    b.baseline_n,
    round(b.baseline_median::numeric, 1)  as baseline_median,
    round(b.baseline_p75::numeric, 1)     as baseline_p75,

    -- "x times normal" for the dashboard, based on the 2-week average (NULL when normal is 0)
    round((w.cases_2w_avg / nullif(b.baseline_median, 0))::numeric, 2) as times_normal,

    case
        when coalesce(b.baseline_n, 0) < {{ var('min_baseline_values') }} then 'Insufficient history'
        when w.cases_2w_avg < {{ var('min_cases_for_alert') }}             then 'Low'  -- too few cases to call it unusual
        when w.cases_2w_avg > b.baseline_p75                               then 'High'
        when w.cases_2w_avg > b.baseline_median                            then 'Moderate'
        else 'Low'
    end as situation_level

from weeks w
left join baseline b
    on b.district = w.district and b.week_start = w.week_start