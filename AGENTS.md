# AGENTS.md

Guidance for AI coding agents and reviewers working in this repository.

## Purpose
A public portfolio project: a small data platform on public NYC taxi data. Clarity and correctness matter more than scale. Keep it small.

## Commands (run from the repo root)
- `make setup` install Python and Node dependencies
- `make ci` full pipeline on synthetic data: sample, load, `dbt build`, export, site
- `make build` run dbt models and all tests
- `make preview` serve `public/` on http://localhost:8000
- Real data: `make ingest-tlc MONTHS="2024-01"`; MotherDuck: set `motherduck_token`, then `DBT_TARGET=prod`

## Layout
- `ingestion/` loads raw data into the `raw` schema (idempotent per month)
- `dbt/` models: `staging/` (clean) and `marts/` (contract-enforced, the public interface)
- `scripts/export_marts.py` writes CSV, Parquet and summaries; `scripts/build_site.py` assembles `public/`
- `site/` the static page; `public/` and `data/` are generated and git-ignored
- `docs/decisions/` architecture decision records

## Rules
1. **Marts are a contract.** Changing a mart column name or type means updating `dbt/models/marts/schema.yml`, `site/app.js` and the README table together. The contract fails the build otherwise.
2. **Never weaken a quality gate to make a build pass.** If `assert_reject_rate_below_5pct` fails, investigate the upstream data first.
3. **No secrets in the repo or the browser.** The MotherDuck token exists only as a GitHub secret. The page reads exported files, never the warehouse.
4. **Real vs synthetic data must stay labelled.** `DATA_LABEL` flows into the page banner and `summary.md`.
5. **No runtime third-party hosts in the page.** DuckDB-WASM and Chart.js are vendored at build time. The browser reads CSV because DuckDB-WASM would fetch its Parquet extension from a third-party host.
6. **Cost stays at zero.** Do not add services that need a paid plan without writing an ADR.
7. Add a decision record in `docs/decisions/` for any change to the stack.

## Testing expectations
Run `make ci` before proposing a change. For page changes, also load `public/` in a browser and check that the KPI numbers match `public/summary.md`.

## Conventions
- SQL: lowercase keywords not required; CTEs over nested subqueries; one model, one grain, stated in a comment at the top.
- Python: standard library plus duckdb/pandas; small scripts with a docstring and argparse.
