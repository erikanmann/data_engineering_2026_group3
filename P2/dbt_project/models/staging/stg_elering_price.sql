-- Silver: Estonian electricity price per local hour.
-- Elering publishes 15-minute prices; the hourly price is their average.
select
    {{ local_hour('timestamp') }}  as hour_start,
    avg(nps_estonia)               as price_eur_mwh,
    count(*)                       as interval_count
from {{ source('bronze', 'electricity_price_data') }}
where nps_estonia is not null
group by 1
