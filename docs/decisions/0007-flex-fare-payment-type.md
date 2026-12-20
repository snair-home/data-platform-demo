# 0007. payment_type 0 is Flex Fare, not "Other"

**Status:** accepted

**Context.** Recent TLC data carries a large block of trips with `payment_type = 0`, a code older data dictionaries did not list: ~30% of all trips in 2026-08 to 2026-10, stable week over week. The current TLC data dictionary defines it as "Flex Fare trip": app-booked, upfront-price trips. These rows are structurally different — no passenger count, rate code, surcharges or recorded tips. The staging model previously folded them into "Other", which hid a real market shift and made the findings meaningless ("Other 30%").

**Decision.** Map `payment_type = 0` to `'Flex Fare'` in `stg_yellow_trips` and add it to the `accepted_values` test. Surface the phenomenon in the dashboard with a 100%-stacked weekly payment-mix chart, and add a generated sentence to `summary.md` when Flex Fare trips are present, so the findings stay truthful on any data.

**Consequences.**
- The mart contract is unchanged: `payment_type_desc` keeps its name and type; only its value set gained a member that was always there in reality.
- Trip counts and fares are unaffected — this is a labelling correction, not a filter change.
- Analysts must remember Flex Fare trips have no recorded tips: the tip KPI is computed on credit-card trips only, which remains correct.
