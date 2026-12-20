# 0002. A hand-built DuckDB-WASM page instead of a BI framework

**Status:** accepted (December 2026)

**Context.** The goal is an interactive dashboard that anyone, including an automated reviewer, can open without logging in, hosted for free, with filters that run in the browser.

**Options considered.**
- *Evidence (legacy, static).* Matches the goal, but the open-source repository was replaced in August 2026 by Evidence Core, and the legacy npm package was last updated in February 2026, so it is frozen.
- *Evidence Core (current).* Builds to Docker containers with basic authentication and queries the database live. That needs a container host and a server-side credential, which conflicts with the free-hosting and no-login goals.
- *Observable Framework.* Static and capable, but JavaScript-first and without a recent release at the time of writing.
- *Custom page with DuckDB-WASM.* A few hundred lines of plain JavaScript, no framework to age.

**Decision.** Build the page by hand with DuckDB-WASM and Chart.js, both vendored at build time.

**Consequences.**
- Free static hosting, no credentials in the browser, real SQL in the page, and a "run your own SQL" box for inspection.
- The maintenance burden is mine. Framework conveniences (themes, components) are traded for control.
- Revisit if Evidence Core adds a static output or a free self-host path.
