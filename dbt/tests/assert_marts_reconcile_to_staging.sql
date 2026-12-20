-- Reconciliation: every mart must account for exactly the trips in staging.
with expected as (select count(*) as n from {{ ref('stg_yellow_trips') }})
select 'mart_daily_summary' as mart, e.n as expected, (select sum(trips) from {{ ref('mart_daily_summary') }}) as actual
from expected e
where e.n <> (select sum(trips) from {{ ref('mart_daily_summary') }})
union all
select 'mart_hourly_profile', e.n, (select sum(trips) from {{ ref('mart_hourly_profile') }})
from expected e
where e.n <> (select sum(trips) from {{ ref('mart_hourly_profile') }})
union all
select 'mart_borough_flows', e.n, (select sum(trips) from {{ ref('mart_borough_flows') }})
from expected e
where e.n <> (select sum(trips) from {{ ref('mart_borough_flows') }})
