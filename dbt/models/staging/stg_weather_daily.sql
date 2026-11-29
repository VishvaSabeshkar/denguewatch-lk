select
    district,
    day,
    precipitation_mm,
    rain_mm,
    temp_mean_c,
    temp_max_c,
    temp_min_c
from {{ source('raw', 'weather_daily') }}