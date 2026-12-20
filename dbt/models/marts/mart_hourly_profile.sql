-- Grain: one row per ISO day of week (1 = Monday) x hour of day.
select
    cast(isodow(pickup_at) as integer)         as day_of_week,
    cast(hour(pickup_at) as integer)           as hour_of_day,
    count(*)                                   as trips,
    round(avg(fare_amount), 2)                 as avg_fare,
    round(avg(nullif(trip_distance_mi, 0)), 2)            as avg_distance_mi,
    -- average speed of trips with captured mileage; implausible speeds (>= 80 mph) excluded
    round(avg(case
        when trip_distance_mi > 0 and duration_min >= 1
             and trip_distance_mi / (duration_min / 60.0) < 80
        then trip_distance_mi / (duration_min / 60.0) end), 1) as avg_speed_mph
from {{ ref('stg_yellow_trips') }}
group by 1, 2
