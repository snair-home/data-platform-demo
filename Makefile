SHELL := /bin/bash
export DBT_SEND_ANONYMOUS_USAGE_STATS := false

MONTHS ?= 2024-01
PYTHON := $(CURDIR)/.venv/bin/python
DBT := $(CURDIR)/.venv/bin/dbt build --project-dir dbt --profiles-dir dbt

.PHONY: setup sample ingest-sample ingest-tlc build site ci preview clean

setup:            ## install Python and Node dependencies
	uv venv .venv
	uv pip install --python .venv/bin/python -r requirements.txt
	npm ci

sample:           ## generate synthetic sample data (no network needed)
	$(PYTHON) ingestion/make_sample.py

ingest-sample: sample   ## load the sample into the local DuckDB file
	$(PYTHON) ingestion/load_raw.py --source sample --months $(MONTHS)

ingest-tlc:       ## load real NYC TLC data (set TARGET=md:demo_taxi for MotherDuck)
	$(PYTHON) ingestion/load_raw.py --source tlc --months $(MONTHS) $(if $(TARGET),--target $(TARGET),)

build:            ## dbt: run models and all tests
	$(DBT)

site:             ## export marts and assemble the deployable site in public/
	rm -rf public && mkdir -p public
	$(PYTHON) scripts/export_marts.py --out public/data
	$(PYTHON) scripts/build_site.py

ci: ingest-sample build site   ## everything CI runs on a pull request, with no accounts or secrets

preview:          ## serve public/ at http://localhost:8000
	cd public && $(PYTHON) -m http.server 8000

clean:
	rm -rf data public target logs dbt/target dbt/logs
