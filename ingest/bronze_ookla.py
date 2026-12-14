#!/usr/bin/env python3
"""
Pulls Egypt's mobile tiles out of the public Ookla bucket and lands them as
parquet, one file per quarter, published columns untouched.

The cut here is a rectangle, not the country. A box is one comparison per row
and needs nothing installed; the real border is a point-in-polygon test in
transform/silver_tiles.py, which is also where tiles get a city. Every row keeps
the source URL and the ingest time, so any number can be traced to a download.

A partition that already exists is never rewritten, so a rerun costs one count(*).
"""
import datetime as dt
import os
import sys

import duckdb

BUCKET = "https://ookla-open-data.s3.amazonaws.com/parquet/performance"
TYPE = "mobile"
QUARTERS = [(2024, 4), (2025, 1), (2025, 2), (2025, 3), (2025, 4),
            (2026, 1), (2026, 2), (2026, 3)]
BBOX = (24.7, 22.0, 36.9, 31.7)  # west, south, east, north
# A box around Egypt, so it also contains the Negev, Gaza, southern Jordan, north-west
# Saudi Arabia and a wide strip of the Red Sea. That is fine here and cheaper than the
# alternative; the real border is applied in silver.
ROOT = os.environ.get("LAKE_ROOT", "data/bronze")
RUN_TS = dt.datetime.now(dt.timezone.utc).isoformat()


def source_url(year, quarter):
    month = (quarter - 1) * 3 + 1
    return (f"{BUCKET}/type={TYPE}/year={year}/quarter={quarter}/"
            f"{year}-{month:02d}-01_performance_{TYPE}_tiles.parquet")


def ingest(con, year, quarter):
    out_dir = os.path.join(ROOT, "source=ookla", f"type={TYPE}",
                           f"year={year}", f"quarter={quarter}")
    out_path = os.path.join(out_dir, "egypt_tiles.parquet")
    if os.path.exists(out_path):
        n = con.execute("SELECT count(*) FROM read_parquet(?)", [out_path]).fetchone()[0]
        return "skipped", n, out_path
    url = source_url(year, quarter)
    os.makedirs(out_dir, exist_ok=True)
    west, south, east, north = BBOX
    con.execute(f"""
        COPY (
            SELECT *, {year} AS source_year, {quarter} AS source_quarter,
                   '{url}' AS source_url, '{RUN_TS}' AS ingest_ts_utc
            FROM read_parquet('{url}')
            WHERE tile_x BETWEEN {west} AND {east}
              AND tile_y BETWEEN {south} AND {north}
        ) TO '{out_path}' (FORMAT PARQUET)
    """)
    n = con.execute("SELECT count(*) FROM read_parquet(?)", [out_path]).fetchone()[0]
    return "written", n, out_path


def main():
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs;")
    total = 0
    for year, quarter in QUARTERS:
        status, n, path = ingest(con, year, quarter)
        total += n
        print(f"{status:8s} {year} Q{quarter}  tiles={n:>6,}")
    print(f"total Egypt tiles: {total:,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
