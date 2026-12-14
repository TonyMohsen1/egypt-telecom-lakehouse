#!/usr/bin/env python3
"""
Bronze: land Egypt's mobile-network tiles from Ookla Open Data, raw.

  * Raw stays raw: the published columns are stored untouched, plus provenance.
  * Partitioned: source / type / year / quarter.
  * Idempotent: one file per partition, an existing file is never rewritten.
  * Loud failures: a quarter that will not download fails the run.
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
