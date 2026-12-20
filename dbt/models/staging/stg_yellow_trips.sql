-- Cleans raw trips. Rows that fail a validity rule are dropped here, and the
-- singular test assert_reject_rate_below_5pct fails the build if too many go.
select
    pickup_at,
    dropoff_at,
    vendor_id,
    passenger_count,
    trip_distance_mi,
    pickup_location_id,
    dropoff_location_id,
    payment_type,
    case payment_type
        when 0 then 'Flex Fare'
        when 1 then 'Credit card'
        when 2 then 'Cash'
        when 3 then 'No charge'
        when 4 then 'Dispute'
        else 'Other'
    end as payment_type_desc,
    fare_amount,
    tip_amount,
    total_amount,
    date_diff('second', pickup_at, dropoff_at) / 60.0 as duration_min,
    source_month
from {{ source('raw', 'yellow_trips') }}
where pickup_at < dropoff_at
  and date_diff('minute', pickup_at, dropoff_at) <= 360   -- trips over 6h are data errors
  and trip_distance_mi >= 0  -- zero-distance rows are real trips with uncaptured mileage (see docs/decisions/0006)
  and trip_distance_mi <= 200
  and fare_amount >= 0
  and total_amount between 0 and 1000
  and strftime(pickup_at, '%Y-%m') = source_month          -- drop stray out-of-month timestamps
