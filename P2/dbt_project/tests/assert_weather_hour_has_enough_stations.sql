-- Each weather snapshot should contain a reasonable number of stations
-- (the feed normally has ~150). Fewer suggests a partial or broken response.
select date_key, time_key, count(*) as station_count
from {{ ref('fact_weather_hourly') }}
group by date_key, time_key
having count(*) < 50
