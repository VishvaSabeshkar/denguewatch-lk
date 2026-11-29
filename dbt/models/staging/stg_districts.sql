select
    district,
    province,
    latitude,
    longitude
from {{ source('raw', 'districts') }}