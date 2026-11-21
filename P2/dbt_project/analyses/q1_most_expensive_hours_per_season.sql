-- Q1: Which hours of the day are the most expensive per season?
with hourly_season_price as (
    select
        d.season,
        t.hour,
        avg(e.price) as avg_price
    from {{ ref('fact_energy_hourly') }} e
    join {{ ref('dim_date') }} d on e.date_key = d.date_key
    join {{ ref('dim_time') }} t on e.time_key = t.time_key
    where e.price is not null
    group by d.season, t.hour
),

ranked_hours as (
    select
        season,
        hour,
        avg_price,
        rank() over (partition by season order by avg_price desc) as price_rank
    from hourly_season_price
)

select
    season,
    hour,
    round(avg_price, 2) as avg_price
from ranked_hours
where price_rank <= 3
order by season, price_rank
