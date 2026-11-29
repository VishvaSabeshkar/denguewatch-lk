select * from {{ ref('stg_dengue_weekly') }}
where cases < 0