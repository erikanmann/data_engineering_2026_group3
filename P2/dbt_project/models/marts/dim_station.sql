-- Gold: DimStation (SCD type 1). Station attributes change rarely and only the
-- current name/coordinates are needed (weather is averaged across stations),
-- so the table is rebuilt from the current bronze state on every run.
select
    {{ dbt_utils.generate_surrogate_key(['name']) }}            as station_key,
    id                                                         as station_id,
    name,
    wmocode                                                    as wmo_code,
    longitude,
    latitude
from {{ source('bronze', 'stations') }}
