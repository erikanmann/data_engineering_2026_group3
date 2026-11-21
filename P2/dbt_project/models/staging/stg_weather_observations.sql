-- Silver: one row per weather station per local hour.
-- Joins the three normalized bronze tables and keeps the latest snapshot
-- if two snapshots fall into the same local hour (manual re-run, autumn DST change).
with joined as (
    select
        {{ local_hour('o.timestamp') }}  as hour_start,
        o.timestamp                      as observation_ts,
        s.id                             as station_id,
        s.name                           as station_name,
        s.wmocode,
        so.airtemperature                as air_temperature,
        so.windspeed                     as wind_speed,
        so.windspeedmax                  as wind_speed_max,
        so.precipitations                as precipitations,
        so.sunshineduration              as sunshine_duration
    from {{ source('bronze', 'station_observations') }} so
    join {{ source('bronze', 'observations') }} o on o.id = so.observation_id
    join {{ source('bronze', 'stations') }}     s on s.id = so.station_id
),

ranked as (
    select
        *,
        row_number() over (
            partition by station_id, hour_start
            order by observation_ts desc
        ) as rn
    from joined
)

select
    hour_start,
    station_id,
    station_name,
    wmocode,
    air_temperature,
    wind_speed,
    wind_speed_max,
    precipitations,
    sunshine_duration
from ranked
where rn = 1
