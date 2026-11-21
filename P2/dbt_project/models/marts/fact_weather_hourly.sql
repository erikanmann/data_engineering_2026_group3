-- Gold: FactWeatherHourly. Grain: one row per weather station per local hour.
-- Incremental with delete+insert on the grain, same idempotency approach as energy.
{{
    config(
        materialized='incremental',
        unique_key=['date_key', 'time_key', 'station_key'],
        incremental_strategy='delete+insert'
    )
}}

select
    {{ dbt_utils.generate_surrogate_key(['w.hour_start', 'st.station_key']) }}  as fact_key,
    st.station_key,
    to_char(w.hour_start, 'YYYYMMDD')::int      as date_key,
    extract(hour from w.hour_start)::int        as time_key,
    w.hour_start,
    w.air_temperature,
    w.wind_speed,
    w.wind_speed_max,
    w.precipitations,
    w.sunshine_duration
from {{ ref('stg_weather_observations') }} w
join {{ ref('dim_station') }} st on st.station_id = w.station_id
{% if is_incremental() %}
where w.hour_start >= (
    select coalesce(max(hour_start), timestamp '1900-01-01') from {{ this }}
) - interval '{{ var("incremental_lookback_hours") }} hours'
{% endif %}
