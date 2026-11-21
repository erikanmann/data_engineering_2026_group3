-- Q5: Which features correlate best with near-zero (or negative) energy prices?
{% set low_price_threshold = 5 %}  -- EUR/MWh, can be changed
{% set features = [
    'air_temperature', 'wind_speed', 'wind_speed_max', 'precipitations', 'sunshine_duration',
    'wind_production', 'solar_production', 'renewable_share', 'production', 'consumption'
] %}

with hourly_weather as (
    select
        date_key,
        time_key,
        avg(air_temperature)   as air_temperature,
        avg(wind_speed)        as wind_speed,
        max(wind_speed_max)    as wind_speed_max,
        avg(precipitations)    as precipitations,
        avg(sunshine_duration) as sunshine_duration
    from {{ ref('fact_weather_hourly') }}
    group by date_key, time_key
),

price_classification as (
    select
        case when e.price <= {{ low_price_threshold }} then 1.0 else 0.0 end as near_zero_price,
        w.air_temperature,
        w.wind_speed,
        w.wind_speed_max,
        w.precipitations,
        w.sunshine_duration,
        e.wind_production,
        e.solar_production,
        e.renewable_share,
        e.production,
        e.consumption
    from {{ ref('fact_energy_hourly') }} e
    left join hourly_weather w
        on  w.date_key = e.date_key
        and w.time_key = e.time_key
    where e.price is not null
)

select
    feature,
    round(correlation::numeric, 3) as correlation
from (
    {% for f in features %}
    select '{{ f }}' as feature, corr(near_zero_price, {{ f }}) as correlation from price_classification
    {% if not loop.last %}union all{% endif %}
    {% endfor %}
) c
order by abs(correlation) desc nulls last
