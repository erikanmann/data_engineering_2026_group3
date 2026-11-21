-- Silver: Estonian power system per local hour (MW averaged over 15-minute values).
-- Only rows with actual (not planned) production and consumption are used.
--
-- Solar production:
-- * Elering publishes actual solar production about a day late. Bronze rows are only
--   stored once it is published (the pipeline re-requests the last 48 h), so the
--   newest hours appear here about a day later.
-- * Since ~18 Oct 2026 Elering reports actual solar as exactly 0 all day while its own
--   forecast is hundreds of MW (a source data gap). An actual 0 while the forecast is
--   above {{ var('solar_zero_forecast_threshold_mw') }} MW is therefore treated as missing.
-- solar_is_estimated marks hours where the forecast was used.
with quarter_hours as (
    select
        {{ local_hour('timestamp') }}  as hour_start,
        production,
        consumption,
        coalesce(wind_prod, 0)         as wind_prod,
        case
            when solar_prod is null then null
            when solar_prod = 0
             and coalesce(solar_prod_forecast, 0) > {{ var('solar_zero_forecast_threshold_mw') }}
                then null
            else solar_prod
        end                            as solar_actual,
        solar_prod_forecast
    from {{ source('bronze', 'electricity_system_data') }}
    where production is not null
      and consumption is not null
)

select
    hour_start,
    avg(production)                                       as production_mw,
    avg(consumption)                                      as consumption_mw,
    avg(wind_prod)                                        as wind_production_mw,
    avg(coalesce(solar_actual, solar_prod_forecast, 0))   as solar_production_mw,
    bool_or(solar_actual is null)                         as solar_is_estimated,
    count(*)                                              as interval_count
from quarter_hours
group by hour_start
