with region_weeks as (
    -- 1) Add up health regions into districts (Kalmune + Ampara → Ampara)
    select
        source,
        district,
        year,
        week,
        week_start,
        week_end,
        sum(cases) as cases
    from {{ ref('stg_dengue_weekly') }}
    group by 1, 2, 3, 4, 5, 6
),

dengue_weeks as (
    -- 2) If the same week ever comes from 2 sources, prefer the official PDFs
    select *
    from (
        select
            *,
            row_number() over (
                partition by district, week_start
                order by case when source = 'epid_wer' then 1 else 2 end
            ) as source_rank
        from region_weeks
    ) ranked
    where source_rank = 1
      and week_start >= date '2010-01-29'   -- weather starts 2010-01-01 → full 4-week history available
),

weather as (
    select * from {{ ref('stg_weather_daily') }}
)

-- 3) Attach the weather for the week itself and for the 28 days before it
select
    d.district,
    d.year,
    d.week,
    d.week_start,
    d.week_end,
    d.cases,
    d.source,

    sum(w.rain_mm)     filter (where w.day between d.week_start and d.week_end)          as rain_mm_week,
    sum(w.rain_mm)     filter (where w.day between d.week_start - 28 and d.week_start - 1) as rain_mm_prev_4w,
    round(avg(w.temp_mean_c) filter (where w.day between d.week_start and d.week_end), 1) as temp_mean_c_week,
    count(w.day)       filter (where w.day between d.week_start and d.week_end)          as weather_days

from dengue_weeks d
left join weather w
    on  w.district = d.district
    and w.day between d.week_start - 28 and d.week_end
group by 1, 2, 3, 4, 5, 6, 7