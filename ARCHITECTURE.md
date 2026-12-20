# Architecture

## Data flow

1. **Ingest.** `ingestion/load_raw.py` reads monthly Parquet files and the zone lookup, casts to a fixed schema, and writes `raw.yellow_trips` and `raw.taxi_zones`. A month that is already loaded is skipped, so scheduled runs are cheap.
2. **Transform.** dbt builds `stg_yellow_trips` (validity rules), `stg_taxi_zones`, and three marts: `mart_daily_summary`, `mart_hourly_profile`, `mart_borough_flows`.
3. **Test.** 22 data tests plus enforced column contracts on the marts, a reject-rate gate, a grain check, and a reconciliation that every mart accounts for exactly the staged trips.
4. **Export.** `scripts/export_marts.py` writes each mart as CSV and Parquet, and a plain-text `summary.md` and `summary.json`.
5. **Serve.** `scripts/build_site.py` assembles a static site. The page loads the CSVs into DuckDB-WASM and answers every filter and chart with SQL in the browser.
6. **Refresh.** A GitHub Actions workflow runs daily, loads new months into MotherDuck, runs dbt against it, and redeploys the site.

## Environments

| | dev / CI | production |
|---|---|---|
| Warehouse | local DuckDB file | MotherDuck database `demo_taxi` |
| Data | synthetic sample | NYC TLC yellow-taxi trips |
| Switch | `DBT_TARGET=dev` (default) | `DBT_TARGET=prod` plus `motherduck_token` |

## Why the page reads exported files, not the warehouse

A browser cannot hold a warehouse credential safely, and a public live endpoint would let anyone spend the free compute allowance. The marts are small aggregates, so shipping them to the browser is cheap and removes the server and the secret from the design. Data freshness equals the last scheduled run, and the page shows its refresh time.

## Quality controls
- Source tests: required timestamps and zone keys are not null and unique.
- Staging rules drop impossible rows (negative distance, dropoff before pickup, over six hours, out-of-month timestamps).
- Reject-rate gate fails the build if more than 5% of raw rows are dropped.
- Mart contracts fail the build on any column or type drift.
- Reconciliation test: each mart's trip total equals the staging row count.

## Decisions
See `docs/decisions/`.
