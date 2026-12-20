# 0003. GitHub Actions as the scheduler

**Status:** accepted

**Context.** One daily job: load any new month, run dbt, rebuild and deploy the site.

**Decision.** Use a scheduled GitHub Actions workflow. Pull requests run the same pipeline on synthetic data without secrets.

**Consequences.**
- No orchestrator to host or pay for. The pipeline is a handful of sequential steps, so a DAG scheduler would add operations work without adding capability.
- Ingestion is idempotent per month, so reruns and retries are safe and cheap.
- Revisit (Airflow, Dagster or similar) when there are multiple sources, dependencies between jobs, or backfills that need a UI.
