with source as (
    select * from {{ source('raw', 'dengue_weekly') }}
),

aliases as (
    select * from {{ ref('region_aliases') }}
)

select
    s.source,
    s.year,
    s.week,


    case when s.start_date ~ '^\d{4}-' then s.start_date::date
         else to_date(s.start_date, 'MM/DD/YYYY') end  as week_start,
    case when s.end_date ~ '^\d{4}-' then s.end_date::date
         else to_date(s.end_date, 'MM/DD/YYYY') end    as week_end,

    s.district   as region,     -- original name, exactly as in the report
    a.district   as district,   -- official district (NULL = unknown spelling → test fails)
    s.cases,
    s.loaded_at
from source s
left join aliases a
    on a.source_name = s.district