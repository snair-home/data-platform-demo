"""Export the dbt marts for the browser (CSV) and for download (Parquet), plus plain-text summaries.

Reads from a local DuckDB file or MotherDuck (md:<name>) and writes to --out:
    <mart>.csv      read by DuckDB-WASM in the browser (CSV is built in; Parquet would make
                    DuckDB-WASM fetch an extension from a third-party host at runtime)
    <mart>.parquet  the same tables for download and analysis
    summary.json   machine-readable facts about this build
    summary.md     plain-text findings, inlined into the page for readers that don't run JavaScript

The exported files are the only data the public page reads, so the warehouse
(and any token) is never exposed to the browser.
"""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import duckdb

MARTS = ["mart_daily_summary", "mart_hourly_profile", "mart_borough_flows"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def connect(target: str) -> duckdb.DuckDBPyConnection:
    if target.startswith("md:"):
        return duckdb.connect(target)
    return duckdb.connect(target, read_only=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=os.environ.get("DUCKDB_PATH", "data/demo.duckdb"))
    ap.add_argument("--out", default="public/data")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    con = connect(args.source)

    for mart in MARTS:
        con.execute(f"COPY (SELECT * FROM main.{mart}) TO '{out / (mart + '.parquet')}' (FORMAT parquet, COMPRESSION zstd)")
        con.execute(f"COPY (SELECT * FROM main.{mart}) TO '{out / (mart + '.csv')}' (FORMAT csv, HEADER)")

    label = os.environ.get("DATA_LABEL", "Synthetic sample data (random trips with a realistic schema)")
    d = con.execute(
        "SELECT sum(trips), min(pickup_date), max(pickup_date), round(sum(fare_total)/sum(trips),2) FROM main.mart_daily_summary"
    ).fetchone()
    total_trips, d_min, d_max, avg_fare = d
    boroughs = con.execute(
        "SELECT pickup_borough, sum(trips) t FROM main.mart_daily_summary GROUP BY 1 ORDER BY t DESC LIMIT 3"
    ).fetchall()
    payments = con.execute(
        "SELECT payment_type_desc, sum(trips) t FROM main.mart_daily_summary GROUP BY 1 ORDER BY t DESC"
    ).fetchall()
    busiest = con.execute(
        "SELECT hour_of_day, sum(trips) t FROM main.mart_hourly_profile GROUP BY 1 ORDER BY t DESC LIMIT 1"
    ).fetchone()
    busiest_day = con.execute(
        "SELECT day_of_week, sum(trips) t FROM main.mart_hourly_profile GROUP BY 1 ORDER BY t DESC LIMIT 1"
    ).fetchone()
    card = con.execute(
        "SELECT round(100*sum(tip_total)/nullif(sum(fare_total),0),1) FROM main.mart_daily_summary WHERE payment_type_desc = 'Credit card'"
    ).fetchone()[0]
    top_flow = con.execute(
        "SELECT pickup_borough, dropoff_borough, trips FROM main.mart_borough_flows ORDER BY trips DESC LIMIT 1"
    ).fetchone()
    speed_hours = con.execute(
        """
        SELECT hour_of_day,
               sum(avg_speed_mph * trips) FILTER (day_of_week <= 5) / sum(trips) FILTER (day_of_week <= 5) AS mph
        FROM main.mart_hourly_profile GROUP BY 1 ORDER BY 2
        """
    ).fetchall()
    tip_boroughs = con.execute(
        """
        SELECT pickup_borough, round(100*sum(tip_total)/nullif(sum(fare_total),0),1) pct
        FROM main.mart_daily_summary
        WHERE payment_type_desc = 'Credit card'
          AND pickup_borough IN ('Manhattan', 'Queens', 'Brooklyn', 'Bronx', 'Staten Island')
        GROUP BY 1 ORDER BY 2 DESC
        """
    ).fetchall()

    built_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    total_all = sum(p[1] for p in payments)
    pay_txt = ", ".join(f"{n} {100 * t / total_all:.0f}%" for n, t in payments)
    bor_txt = ", ".join(f"{n} ({t:,})" for n, t in boroughs)
    flex = next((t for n, t in payments if n == "Flex Fare"), 0)
    flex_line = ""
    if flex:
        flex_line = (
            f"- Flex Fare trips (payment_type 0: app-booked, upfront-price) are {100 * flex / total_all:.0f}% of all trips."
            " They carry no recorded tips, passenger counts or rate codes in the source data.\n"
        )
    speed_line = ""
    if speed_hours and speed_hours[0][1] is not None:
        slowest, fastest = speed_hours[0], speed_hours[-1]
        drop = round(100 * (1 - slowest[1] / fastest[1]))
        speed_line = (
            f"- The rush hour crawl: weekday trips average {slowest[1]:.1f} mph at {int(slowest[0])}:00"
            f" versus {fastest[1]:.1f} mph at {int(fastest[0])}:00 — a {drop}% drop.\n"
        )
    tip_borough_line = ""
    if tip_boroughs:
        hi, lo = tip_boroughs[0], tip_boroughs[-1]
        tip_borough_line = (
            f"- Highest recorded tipping on credit-card trips: {hi[0]} ({hi[1]}% of fare);"
            f" lowest of the five boroughs: {lo[0]} ({lo[1]}%).\n"
        )

    md = f"""Data: {label}.
Refreshed: {built_at}.
Coverage: {d_min} to {d_max}; {int(total_trips):,} valid trips after cleaning.

Findings in this build:
- Average fare is ${avg_fare}.
- Top pickup boroughs by trips: {bor_txt}.
- Busiest hour of day is {int(busiest[0])}:00; busiest day of week is {DAYS[int(busiest_day[0]) - 1]}.
- Payment mix by trips: {pay_txt}.
{flex_line}- Tips on credit-card trips average {card}% of the fare (cash tips are not recorded in the source).
{tip_borough_line}{speed_line}- Largest borough flow: {top_flow[0]} to {top_flow[1]} with {int(top_flow[2]):,} trips.
"""
    (out / "summary.md").write_text(md, encoding="utf-8")
    (out / "summary.json").write_text(
        json.dumps(
            {
                "data_label": label,
                "built_at": built_at,
                "date_min": str(d_min),
                "date_max": str(d_max),
                "trips": int(total_trips),
                "tables": MARTS,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(md)
    con.close()


if __name__ == "__main__":
    main()
