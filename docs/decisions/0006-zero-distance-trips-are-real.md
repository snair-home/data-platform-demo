# 0006. Zero-distance trips are kept as real trips

**Status:** accepted

**Context.** On real TLC data (2026-08 to 2026-10), the staging validity rules rejected 5.2% of rows, failing the `assert_reject_rate_below_5pct` quality gate. Investigation showed the dominant cause was trips with `trip_distance_mi = 0` (~3.6% of all rows, stable across months). These rows average 18 minutes duration and a $30 fare — they are economically real trips whose mileage was not captured by the recording system, a known characteristic of TLC data. Dropping them would bias every mart toward shorter, cheaper trips.

**Decision.** Keep zero-distance trips in `stg_yellow_trips` (filter changed from `trip_distance_mi > 0` to `>= 0`; negative and over-200-mile rows are still rejected as errors). In the marts, `avg_distance_mi` is computed as `avg(nullif(trip_distance_mi, 0))` so uncaptured mileage does not drag the average toward zero. The 5% reject gate is unchanged; the reject rate on real data falls to ~1.6%, dominated by genuinely invalid rows.

**Consequences.**
- Trip counts, revenue and duration statistics in the marts now include these real trips.
- `avg_distance_mi` means "average over trips with captured mileage"; this is a semantic note, not a contract change — the column name and type are unchanged.
- If a future upstream file shows a *jump* in the zero-distance share rather than the stable ~3.5–3.8%, that should be investigated as a format change.
