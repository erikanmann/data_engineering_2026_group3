-- Q2: How is temperature related to electricity consumption?
-- Weather is first averaged across all stations per hour (P1 design), then joined.
with hourly_weather as (
    select
        date_key,
        time_key,
        avg(air_temperature) as air_temperature
    from {{ ref('fact_weather_hourly') }}
    where air_temperature is not null
    group by date_key, time_key
),

bucketed as (
    select
        e.consumption,
        w.air_temperature,
        case
            when w.air_temperature < -20 then '< -20'
            when w.air_temperature < -10 then '[-20, -10)'
            when w.air_temperature <   0 then '[-10, 0)'
            when w.air_temperature <  10 then '[0, 10)'
            when w.air_temperature <  20 then '[10, 20)'
            when w.air_temperature <  30 then '[20, 30)'
            else '30+'
        end as temperature_range
    from {{ ref('fact_energy_hourly') }} e
    join hourly_weather w
        on  w.date_key = e.date_key
        and w.time_key = e.time_key
    where e.consumption is not null
)

select
    temperature_range,
    round(avg(consumption), 1) as avg_consumption,
    count(*)                   as hours
from bucketed
group by temperature_range
order by min(air_temperature)
