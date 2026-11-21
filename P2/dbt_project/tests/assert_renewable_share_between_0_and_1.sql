-- Renewable share is (wind + solar) / production and must be a fraction.
-- A small tolerance allows for averaging and the solar forecast fallback.
select *
from {{ ref('fact_energy_hourly') }}
where renewable_share < 0
   or renewable_share > 1.05
