-- Grain: one row per pickup date x pickup borough x payment type.
select
    cast(t.pickup_at as date)                  as pickup_date,
    coalesce(z.borough, 'Unknown')             as pickup_borough,
    t.payment_type_desc                        as payment_type_desc,
    count(*)                                   as trips,
    round(avg(nullif(t.trip_distance_mi, 0)), 2)          as avg_distance_mi,
    round(avg(t.fare_amount), 2)               as avg_fare,
    round(sum(t.fare_amount), 2)               as fare_total,
    round(sum(t.tip_amount), 2)                as tip_total
from {{ ref('stg_yellow_trips') }} t
left join {{ ref('stg_taxi_zones') }} z
    on t.pickup_location_id = z.location_id
group by 1, 2, 3
