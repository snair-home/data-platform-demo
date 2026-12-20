# 0008. Rolling three-month ingestion window

**Status:** accepted

**Context.** The first deploy hard-coded the month list in a repository variable, so the daily refresh would never pick up newly published months, and every new month would grow MotherDuck storage linearly forever. The free tier is generous (10 GB at the time of writing) but the project promises zero cost permanently, and an ever-growing extract also stops representing "recent" data.

**Decision.** The refresh workflow calls `load_raw.py --latest 3` instead of a fixed month list. The script HEAD-probes the TLC CDN starting two months back (the publication lag) to find the newest published month, loads any missing months in the trailing three-month window, and then deletes rows whose `source_month` falls outside the window. Explicit `--months` remains available for backfills and local work.

**Consequences.**
- Storage in MotherDuck is bounded at roughly three months (~12M rows); compute per run is bounded because ingestion skips months already loaded.
- The dashboard always shows roughly the most recent quarter, shifting by one month as new files publish.
- Pruning is destructive but safe: the TLC files are immutable, so a pruned month can be reloaded at any time with `--months`.
- If the TLC changes its URL layout, ingestion fails loudly ("no published month found") rather than silently freezing the data.
