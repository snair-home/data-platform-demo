"""Generate a small SYNTHETIC sample shaped like NYC TLC yellow-taxi data.

Used for local development and CI so the pipeline can be tested without
downloading real data. The output is clearly synthetic: it is random data with
a realistic schema, a few deliberately bad rows (so the quality gates have
something to catch), and invented trip patterns.

Usage:
    python ingestion/make_sample.py [--rows 30000] [--out data/sample]
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ZONES = [
    (1, "Manhattan", "Midtown Center", "Yellow Zone"),
    (2, "Manhattan", "Upper East Side", "Yellow Zone"),
    (3, "Manhattan", "East Village", "Yellow Zone"),
    (4, "Brooklyn", "Williamsburg", "Boro Zone"),
    (5, "Brooklyn", "Park Slope", "Boro Zone"),
    (6, "Queens", "Astoria", "Boro Zone"),
    (7, "Queens", "JFK Airport", "Airports"),
    (8, "Queens", "LaGuardia Airport", "Airports"),
    (9, "Bronx", "Mott Haven", "Boro Zone"),
    (10, "Staten Island", "St. George", "Boro Zone"),
    (11, "Manhattan", "Financial District", "Yellow Zone"),
    (12, "Brooklyn", "Downtown Brooklyn", "Boro Zone"),
]

# Relative demand by hour of day (two commute peaks, quiet overnight).
HOUR_WEIGHTS = np.array(
    [2, 1, 1, 1, 1, 2, 4, 7, 9, 8, 6, 6, 7, 7, 7, 7, 8, 10, 11, 10, 8, 7, 5, 3],
    dtype=float,
)


def build(rows: int, month: str, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    start = pd.Timestamp(f"{month}-01")
    days = start.days_in_month

    day = rng.integers(0, days, rows)
    hour = rng.choice(24, rows, p=HOUR_WEIGHTS / HOUR_WEIGHTS.sum())
    minute = rng.integers(0, 60, rows)
    second = rng.integers(0, 60, rows)
    pickup = (
        start
        + pd.to_timedelta(day, unit="D")
        + pd.to_timedelta(hour, unit="h")
        + pd.to_timedelta(minute, unit="m")
        + pd.to_timedelta(second, unit="s")
    )

    distance = np.clip(rng.lognormal(mean=np.log(2.0), sigma=0.8, size=rows), 0.1, 30)
    duration_min = distance * 4 + 5 + rng.gamma(2.0, 2.0, rows)
    dropoff = pickup + pd.to_timedelta(duration_min, unit="m")

    fare = np.round(3.0 + 2.5 * distance + 0.35 * duration_min, 2)
    payment = rng.choice([1, 2, 3, 4], rows, p=[0.78, 0.19, 0.02, 0.01])
    tip = np.where(payment == 1, np.round(fare * rng.uniform(0.08, 0.25, rows), 2), 0.0)
    total = np.round(fare + tip + 3.5, 2)

    zone_ids = [z[0] for z in ZONES]
    zone_w = np.array([10, 8, 6, 4, 3, 3, 3, 2, 1, 0.3, 5, 3], dtype=float)
    zone_w /= zone_w.sum()

    df = pd.DataFrame(
        {
            "VendorID": rng.choice([1, 2], rows).astype("int64"),
            "tpep_pickup_datetime": pickup,
            "tpep_dropoff_datetime": dropoff,
            "passenger_count": rng.choice([1, 2, 3, 4, 5], rows, p=[0.7, 0.15, 0.06, 0.05, 0.04]).astype("float64"),
            "trip_distance": np.round(distance, 2),
            "PULocationID": rng.choice(zone_ids, rows, p=zone_w).astype("int64"),
            "DOLocationID": rng.choice(zone_ids, rows, p=zone_w).astype("int64"),
            "payment_type": payment.astype("int64"),
            "fare_amount": fare,
            "tip_amount": tip,
            "total_amount": total,
        }
    )

    # Deliberately bad rows so the data-quality gates have something to catch.
    bad = rng.choice(rows, int(rows * 0.015), replace=False)
    third = len(bad) // 3
    df.loc[bad[:third], "trip_distance"] = -1.0  # impossible distance
    swap = bad[third : 2 * third]  # dropoff before pickup
    df.loc[swap, "tpep_dropoff_datetime"] = df.loc[swap, "tpep_pickup_datetime"] - pd.Timedelta(minutes=5)
    stray = bad[2 * third :]  # pickup outside the file's month
    df.loc[stray, "tpep_pickup_datetime"] = start - pd.Timedelta(days=1)
    df.loc[stray, "tpep_dropoff_datetime"] = start - pd.Timedelta(days=1) + pd.Timedelta(minutes=10)
    return df


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=30000)
    ap.add_argument("--month", default="2024-01")
    ap.add_argument("--out", default="data/sample")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    df = build(args.rows, args.month)
    df.to_parquet(out / f"yellow_tripdata_{args.month}.parquet", index=False)
    pd.DataFrame(ZONES, columns=["LocationID", "Borough", "Zone", "service_zone"]).to_csv(
        out / "taxi_zone_lookup.csv", index=False
    )
    print(f"Wrote {len(df):,} synthetic rows and {len(ZONES)} zones to {out}/")


if __name__ == "__main__":
    main()
