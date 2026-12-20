# 0001. DuckDB locally, MotherDuck in production

**Status:** accepted

**Context.** The data is a few million rows a month. The project must cost nothing to run and be reproducible by anyone without accounts.

**Decision.** Use DuckDB for development and CI, and MotherDuck as the shared cloud warehouse. One dbt profile switch (`DBT_TARGET`) selects between them; the models are identical.

**Consequences.**
- Zero cost: MotherDuck's free tier (10 GB storage, 10 hours of compute a month at the time of writing) is far above this workload. Re-check the current limits before relying on them.
- Anyone can clone and run `make ci` with no account.
- Not chosen: a large cloud warehouse. The data does not need distributed compute, and its fixed costs would dominate.
