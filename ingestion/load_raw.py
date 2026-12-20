"""Load NYC TLC yellow-taxi trips into the `raw` schema of DuckDB or MotherDuck.

Idempotent per month: a month already loaded is skipped unless --force is given,
so scheduled runs only do real work when a new month is published.

Examples:
    # local DuckDB file, synthetic sample (no network needed)
    python ingestion/load_raw.py --source sample --months 2024-01

    # MotherDuck, real data (needs the motherduck_token environment variable)
    python ingestion/load_raw.py --source tlc --target md:demo_taxi --months 2024-01 2024-02
"""
import argparse
import os
import sys
import urllib.request
from datetime import date
from pathlib import Path

import duckdb

TLC_BASE = "https://d37ci6vzurychx.cloudfront.net"
TRIP_URL = TLC_BASE + "/trip-data/yellow_tripdata_{month}.parquet"
ZONE_URL = TLC_BASE + "/misc/taxi_zone_lookup.csv"

# Only the columns the models use. Casting here absorbs type drift across years.
TRIPS_SELECT = """
    CAST(VendorID AS INTEGER)              AS vendor_id,
    CAST(tpep_pickup_datetime AS TIMESTAMP)  AS pickup_at,
    CAST(tpep_dropoff_datetime AS TIMESTAMP) AS dropoff_at,
    CAST(passenger_count AS INTEGER)       AS passenger_count,
    CAST(trip_distance AS DOUBLE)          AS trip_distance_mi,
    CAST(PULocationID AS INTEGER)          AS pickup_location_id,
    CAST(DOLocationID AS INTEGER)          AS dropoff_location_id,
    CAST(payment_type AS INTEGER)          AS payment_type,
    CAST(fare_amount AS DOUBLE)            AS fare_amount,
    CAST(tip_amount AS DOUBLE)             AS tip_amount,
    CAST(total_amount AS DOUBLE)           AS total_amount
"""


def month_add(year: int, month: int, delta: int) -> str:
    """Shift a year/month by delta months, return 'YYYY-MM'."""
    m = (year * 12 + month - 1) + delta
    return f"{m // 12}-{(m % 12) + 1:02d}"


def month_exists(month: str) -> bool:
    """HEAD-probe the TLC CDN: missing months come back as 403/404."""
    req = urllib.request.Request(TRIP_URL.format(month=month), method="HEAD")
    try:
        with urllib.request.urlopen(req, timeout=15) as res:
            return res.status == 200
    except urllib.error.HTTPError:
        return False


def rolling_months(n: int) -> list[str]:
    """The trailing window of n months ending at the latest published TLC month.

    The TLC publishes with a lag of about two months, so probing starts two
    months back and walks backwards until a published file answers.
    """
    today = date.today()
    for back in range(2, 8):
        candidate = month_add(today.year, today.month, -back)
        if month_exists(candidate):
            return [month_add(*[int(x) for x in candidate.split("-")], -i) for i in range(n - 1, -1, -1)]
    sys.exit("No published TLC month found in the last 8 months; the source layout may have changed.")


def connect(target: str) -> duckdb.DuckDBPyConnection:
    """Open a local DuckDB file or a MotherDuck database (md:<name>)."""
    if target.startswith("md:"):
        if not (os.environ.get("motherduck_token") or os.environ.get("MOTHERDUCK_TOKEN")):
            sys.exit("MotherDuck target needs the motherduck_token environment variable.")
        db = target[3:].split("?")[0]
        admin = duckdb.connect("md:")
        admin.execute(f'CREATE DATABASE IF NOT EXISTS "{db}"')
        admin.close()
        return duckdb.connect(target)
    Path(target).parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(target)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--target", default=os.environ.get("DUCKDB_PATH", "data/demo.duckdb"))
    ap.add_argument("--source", choices=["tlc", "sample"], default="sample")
    ap.add_argument("--months", nargs="+", help="e.g. 2024-01 2024-02")
    ap.add_argument("--latest", type=int, metavar="N",
                    help="rolling window: the N months ending at the latest published TLC month; "
                         "months outside the window are pruned after loading")
    ap.add_argument("--sample-dir", default="data/sample")
    ap.add_argument("--force", action="store_true", help="reload months that are already loaded")
    args = ap.parse_args()

    if args.latest:
        if args.source != "tlc":
            sys.exit("--latest only makes sense with --source tlc")
        args.months = rolling_months(args.latest)
        print(f"rolling window: {' '.join(args.months)}")
    if not args.months:
        sys.exit("give --months or --latest")

    con = connect(args.target)
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS raw.yellow_trips (
            vendor_id INTEGER, pickup_at TIMESTAMP, dropoff_at TIMESTAMP,
            passenger_count INTEGER, trip_distance_mi DOUBLE,
            pickup_location_id INTEGER, dropoff_location_id INTEGER,
            payment_type INTEGER, fare_amount DOUBLE, tip_amount DOUBLE,
            total_amount DOUBLE, source_month VARCHAR, loaded_at TIMESTAMP
        )
        """
    )

    # Zone lookup is small and static: replace it each run.
    zone_src = f"{args.sample_dir}/taxi_zone_lookup.csv" if args.source == "sample" else ZONE_URL
    con.execute(
        f"""
        CREATE OR REPLACE TABLE raw.taxi_zones AS
        SELECT CAST(LocationID AS INTEGER) AS location_id, Borough AS borough,
               Zone AS zone, service_zone
        FROM read_csv_auto('{zone_src}')
        """
    )

    for month in args.months:
        loaded = con.execute(
            "SELECT count(*) FROM raw.yellow_trips WHERE source_month = ?", [month]
        ).fetchone()[0]
        if loaded and not args.force:
            print(f"{month}: already loaded ({loaded:,} rows), skipping")
            continue
        src = (
            f"{args.sample_dir}/yellow_tripdata_{month}.parquet"
            if args.source == "sample"
            else TRIP_URL.format(month=month)
        )
        con.execute("DELETE FROM raw.yellow_trips WHERE source_month = ?", [month])
        con.execute(
            f"""
            INSERT INTO raw.yellow_trips
            SELECT {TRIPS_SELECT}, '{month}' AS source_month, now()::TIMESTAMP AS loaded_at
            FROM read_parquet('{src}')
            """
        )
        n = con.execute("SELECT count(*) FROM raw.yellow_trips WHERE source_month = ?", [month]).fetchone()[0]
        print(f"{month}: loaded {n:,} rows from {args.source}")

    if args.latest:
        stale = con.execute(
            "SELECT source_month, count(*) FROM raw.yellow_trips WHERE source_month NOT IN ("
            + ", ".join("?" for _ in args.months)
            + ") GROUP BY 1",
            args.months,
        ).fetchall()
        for month, count in stale:
            con.execute("DELETE FROM raw.yellow_trips WHERE source_month = ?", [month])
            print(f"{month}: pruned {count:,} rows (outside the rolling window)")

    con.close()


if __name__ == "__main__":
    main()
