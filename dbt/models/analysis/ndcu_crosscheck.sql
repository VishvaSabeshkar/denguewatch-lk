{{ config(materialized='view', schema='analysis', tags=['analysis']) }}

-- Cross-check: our 2026 year-to-date total (from the weekly reports we loaded)
-- against National Dengue Control Unit (NDCU) totals quoted in the news.
-- They are different reporting systems, so small gaps are expected; big gaps deserve a look.

with checkpoints as (
    select
        as_of_date,
        total_cases_ytd as ndcu_ytd,
        source_name,
        source_url
    from {{ ref('ndcu_checkpoints') }}
),

ours as (
    -- every 2026 week (they start 2025-12-29) that ended on or before the checkpoint date
    select
        c.as_of_date,
        sum(f.cases)                 as wer_ytd_loaded,
        max(f.week_end)              as last_week_end_included,
        count(distinct f.week_start) as weeks_included
    from checkpoints c
    join {{ ref('fct_district_week') }} f
        on  f.week_start >= date '2025-12-29'
        and f.week_end   <= c.as_of_date
    group by c.as_of_date
)

select
    c.as_of_date,
    c.ndcu_ytd,
    o.wer_ytd_loaded,
    o.last_week_end_included,
    o.weeks_included,
    round(100.0 * (o.wer_ytd_loaded - c.ndcu_ytd) / nullif(c.ndcu_ytd, 0), 1) as diff_pct,
    c.source_name,
    c.source_url
from checkpoints c
left join ours o using (as_of_date)
order by c.as_of_date