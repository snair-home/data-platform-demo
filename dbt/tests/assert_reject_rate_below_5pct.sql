-- Quality gate: fails the build if more than 5% of raw trips were rejected in staging.
-- A sudden jump usually means the upstream file format or semantics changed.
select raw_rows, kept_rows
from (
    select
        (select count(*) from {{ source('raw', 'yellow_trips') }}) as raw_rows,
        (select count(*) from {{ ref('stg_yellow_trips') }})        as kept_rows
)
where kept_rows < raw_rows * 0.95
