-- Gold: FactEnergyHourly. Grain: one row per local (Europe/Tallinn) hour.
-- Incremental: the latest hours (minus a lookback window) are re-processed and
-- replaced with delete+insert on the grain, so re-runs are idempotent.
{{
    config(
        materialized='incremental',
        unique_key=['date_key', 'time_key'],
        incremental_strategy='delete+insert'
    )
}}

with price as (
    select * from {{ ref('stg_elering_price') }}
),

system as (
    select * from {{ ref('stg_elering_system') }}
),

hourly as (
    select
        coalesce(p.hour_start, s.hour_start)  as hour_start,
        p.price_eur_mwh,
        s.consumption_mw,
        s.production_mw,
        s.wind_production_mw,
        s.solar_production_mw
    from price p
    full outer join system s on s.hour_start = p.hour_start
)

select
    to_char(hour_start, 'YYYYMMDD')::bigint * 100
        + extract(hour from hour_start)::int                      as fact_key,
    to_char(hour_start, 'YYYYMMDD')::int                          as date_key,
    extract(hour from hour_start)::int                            as time_key,
    hour_start,
    round(price_eur_mwh, 2)                                       as price,
    round(consumption_mw, 2)                                      as consumption,
    round(production_mw, 2)                                       as production,
    round(wind_production_mw, 2)                                  as wind_production,
    round(solar_production_mw, 2)                                 as solar_production,
    round(
        (wind_production_mw + solar_production_mw) / nullif(production_mw, 0),
        4
    )                                                             as renewable_share
from hourly
{% if is_incremental() %}
where hour_start >= (
    select coalesce(max(hour_start), timestamp '1900-01-01') from {{ this }}
) - interval '{{ var("incremental_lookback_hours") }} hours'
{% endif %}
