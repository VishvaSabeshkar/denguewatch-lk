{{ config(severity='warn') }}
select source, year, week, region, week_start, week_end
from {{ ref('stg_dengue_weekly') }}
where year >= 2010
  and week_end - week_start <> 6