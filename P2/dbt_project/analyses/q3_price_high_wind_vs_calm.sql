-- Q3: How does the average electricity price differ between high-wind and calm hours?
-- Calm = hourly wind speed <= 25th percentile, high wind = >= 75th percentile.
with hourly_weather as (
    select
        date_key,
        time_key,
        avg(wind_speed) as wind_speed
    from {{ ref('fact_weather_hourly') }}
    where wind_speed is not null
    group by date_key, time_key
),

hourly_data as (
    select
        e.price,
        w.wind_speed
    from {{ ref('fact_energy_hourly') }} e
    join hourly_weather w
        on  w.date_key = e.date_key
        and w.time_key = e.time_key
    where e.price is not null
),

wind_thresholds as (
    select
        percentile_cont(0.25) within group (order by wind_speed) as calm_threshold,
        percentile_cont(0.75) within group (order by wind_speed) as high_wind_threshold
    from hourly_data
),

classified as (
    select
        h.price,
        case
            when h.wind_speed <= t.calm_threshold      then 'Calm wind'
            when h.wind_speed >= t.high_wind_threshold then 'High wind'
            else 'Medium wind'
        end as wind_category
    from hourly_data h
    cross join wind_thresholds t
)

select
    wind_category,
    round(avg(price), 2) as avg_price,
    count(*)             as hours
from classified
group by wind_category
order by avg_price
