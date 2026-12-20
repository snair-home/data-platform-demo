-- Grain: one row per pickup borough x dropoff borough.
select
    coalesce(zp.borough, 'Unknown')            as pickup_borough,
    coalesce(zd.borough, 'Unknown')            as dropoff_borough,
    count(*)                                   as trips,
    round(avg(t.fare_amount), 2)               as avg_fare,
    round(avg(nullif(t.trip_distance_mi, 0)), 2)          as avg_distance_mi
from {{ ref('stg_yellow_trips') }} t
left join {{ ref('stg_taxi_zones') }} zp on t.pickup_location_id = zp.location_id
left join {{ ref('stg_taxi_zones') }} zd on t.dropoff_location_id = zd.location_id
group by 1, 2
