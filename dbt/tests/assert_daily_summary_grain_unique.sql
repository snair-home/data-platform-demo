-- Grain check: mart_daily_summary must have one row per date x borough x payment type.
select pickup_date, pickup_borough, payment_type_desc, count(*) as n
from {{ ref('mart_daily_summary') }}
group by 1, 2, 3
having count(*) > 1
