# 0005. uv for the Python environment

**Status:** accepted

**Context.** The project needs a reproducible Python environment for duckdb, pandas and dbt. macOS does not guarantee a `pip` on PATH, and installing into the system Python is fragile.

**Decision.** Use `uv` to create a project-local virtual environment in `.venv/` and install `requirements.txt` into it. The Makefile pins `PYTHON` and `DBT` to absolute paths inside `.venv/`, so every `make` target uses the project environment regardless of the caller's shell.

**Consequences.**
- `make setup` requires `uv` (https://docs.astral.sh/uv/) instead of a system `pip`; `.venv/` stays git-ignored.
- Installs are much faster and isolated from the system Python.
- Not chosen: plain `python -m venv` + `pip`. It works but is slower, and `pip` was not on PATH on the development machine.
