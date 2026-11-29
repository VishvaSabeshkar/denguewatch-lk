{{ config(severity='warn') }}
select district, week_start, weather_days
from {{ ref('fct_district_week') }}
where weather_days <> 7