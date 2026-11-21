-- Gold: DimTime (static). One row per hour of the day.
select
    h                                  as time_key,
    h                                  as hour,
    case
        when h between 0 and 5   then 'Night'
        when h between 6 and 11  then 'Morning'
        when h between 12 and 17 then 'Afternoon'
        else 'Evening'
    end                                as time_of_day
from generate_series(0, 23) as h
