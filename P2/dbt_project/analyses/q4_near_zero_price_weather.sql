-- Q4: On which days were prices near zero (or negative) and what were the weather conditions then?
{% set low_price_threshold = 5 %}  -- EUR/MWh, can be changed

with hourly_weather as (
    select
        date_key,
        time_key,
        avg(air_temperature) as avg_air_temperature,
        avg(wind_speed)      as avg_wind_speed,
        max(wind_speed_max)  as max_wind_speed,
        avg(precipitations)  as avg_precipitations
    from {{ ref('fact_weather_hourly') }}
    group by date_key, time_key
)

select
    d.date_full,
    t.hour,
    e.price,
    round(w.avg_air_temperature, 1) as avg_air_temperature,
    round(w.avg_wind_speed, 1)      as avg_wind_speed,
    w.max_wind_speed,
    round(w.avg_precipitations, 1)  as avg_precipitations,
    e.wind_production,
    e.solar_production,
    e.renewable_share,
    e.production,
    e.consumption
from {{ ref('fact_energy_hourly') }} e
join {{ ref('dim_date') }} d on e.date_key = d.date_key
join {{ ref('dim_time') }} t on e.time_key = t.time_key
left join hourly_weather w
    on  w.date_key = e.date_key
    and w.time_key = e.time_key
where e.price <= {{ low_price_threshold }}
order by d.date_full, t.hour
