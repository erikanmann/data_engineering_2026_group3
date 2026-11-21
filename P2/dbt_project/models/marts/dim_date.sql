-- Gold: DimDate (static). Calendar attributes never change,
-- so the table is generated for a fixed range (vars date_spine_start / date_spine_end).
with days as (
    select generate_series(
        date '{{ var("date_spine_start") }}',
        date '{{ var("date_spine_end") }}',
        interval '1 day'
    )::date as d
)

select
    to_char(d, 'YYYYMMDD')::int        as date_key,
    d                                  as date_full,
    extract(day from d)::int           as day,
    extract(month from d)::int         as month,
    extract(year from d)::int          as year,
    case
        when extract(month from d) in (12, 1, 2) then 'Winter'
        when extract(month from d) in (3, 4, 5)  then 'Spring'
        when extract(month from d) in (6, 7, 8)  then 'Summer'
        else 'Autumn'
    end                                as season,
    trim(to_char(d, 'Day'))            as week_day,
    extract(isodow from d) >= 6        as is_weekend
from days
