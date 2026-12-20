# 0004. The browser reads CSV; Parquet is for download

**Status:** accepted

**Context.** DuckDB-WASM reads Parquet through an extension that it downloads at runtime from a third-party host (extensions.duckdb.org). That adds a hidden dependency and a failure mode to a page meant to work on its own.

**Decision.** Export each mart as CSV for the page and as Parquet for download and analysis. CSV support is built into DuckDB-WASM.

**Consequences.**
- The deployed page depends only on its own files. The marts are small aggregates, so the CSV size penalty is negligible.
- If a mart grows large, move it to Parquet and self-host the extension via DuckDB's `custom_extension_repository` setting.
