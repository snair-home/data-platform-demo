# Data platform demo: NYC taxi analytics

**What this is:** a small, complete data platform I built to demonstrate my data engineering practice on public data. It covers ingestion, tested transformations, a cloud warehouse, scheduled refresh, and an interactive dashboard that runs SQL in the visitor's browser.

**Live site:** https://snair-home.github.io/data-platform-demo/
**Agent-readable summary:** `llms.txt` and `summary.md` on the live site.

## What it demonstrates

| Skill | Where to look |
|---|---|
| Ingestion, idempotent and incremental | `ingestion/load_raw.py` loads one month at a time and skips months already loaded |
| Transformation with tests | `dbt/`: staging cleaning, three marts, 22 data tests, enforced column contracts |
| Data-quality gates | `dbt/tests/`: reject-rate gate, grain check, mart-to-staging reconciliation |
| Warehouse | DuckDB locally, MotherDuck in production, selected by one profile switch |
| Orchestration and cost | `.github/workflows/refresh.yml`: daily GitHub Actions run; the whole stack costs $0 |
| Serving | `site/` and `scripts/`: static page, in-browser DuckDB-WASM, no server and no exposed credentials |
| Engineering practice | [AGENTS.md](AGENTS.md), [ARCHITECTURE.md](ARCHITECTURE.md), decision records in [docs/decisions/](docs/decisions/) |

## Architecture in one paragraph

Python loads raw trip records into a `raw` schema. dbt cleans them in staging and builds three small marts whose column names and types are enforced as contracts. An export step writes the marts as CSV (read by the browser) and Parquet (for download), plus a plain-text summary. A static page loads the CSVs into DuckDB-WASM, so every filter and chart is a real SQL query running on the visitor's machine. A scheduled workflow refreshes the warehouse and redeploys the site daily: ingestion auto-detects the latest published TLC month and keeps a rolling three-month window, pruning older months so storage and compute stay bounded in the free tier. See [ARCHITECTURE.md](ARCHITECTURE.md).

## Run it locally (no accounts needed)

Needs [uv](https://docs.astral.sh/uv/) and Node.js installed.

```bash
make setup      # uv (Python env) + npm dependencies
make ci         # synthetic data -> dbt build (27 checks) -> site in public/
make preview    # http://localhost:8000
```

To use real data: `make ingest-tlc MONTHS="2024-01"`, then `make build site`. For the rolling recent quarter used in production, call `.venv/bin/python ingestion/load_raw.py --source tlc --latest 3` instead. For MotherDuck, set `motherduck_token` and run with `DBT_TARGET=prod` (see `AGENTS.md`).

## Data

NYC Taxi & Limousine Commission yellow-taxi trip records, a public dataset. The TLC makes no representation as to the accuracy of the data. Local runs and pull requests use **synthetic** data with the same schema, and the page labels which one it is showing. The deployed site covers the most recent quarter, shifting as new months publish.
