-- Every hour older than the Elering publication lag should have a price.
-- (The newest hours can legitimately miss values that are published later.)
{{ config(severity='warn') }}
select *
from {{ ref('fact_energy_hourly') }}
where price is null
  and hour_start < (now() at time zone 'Europe/Tallinn') - interval '3 hours'
