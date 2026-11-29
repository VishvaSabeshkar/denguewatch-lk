select district, week_start, count(*) as n
from {{ ref('fct_district_week') }}
group by 1, 2
having count(*) > 1