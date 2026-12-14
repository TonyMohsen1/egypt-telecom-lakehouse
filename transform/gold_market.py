#!/usr/bin/env python3
"""
Builds the three gold tables from silver.tiles.

national_quarter is one row per quarter, averaged over tiles. city_quarter is
city x quarter weighted by speedtests, because a city with 800 tests and one with
39,000 should not count the same. city_latest is the newest quarter with the
change since a year earlier, so the chart script does not have to work it out.

Same for the numbers in the README: they come from these three tables, not from
silver, so a chart and a sentence cannot disagree.
"""
import os
import sys

import duckdb


def show(con, sql):
    """طباعة نتيجة استعلام كجدول من غير pandas."""
    cur = con.execute(sql)
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    widths = [len(str(c)) for c in cols]
    for r in rows:
        for i, v in enumerate(r):
            widths[i] = max(widths[i], len(str(v)))
    line = "  ".join(c.ljust(widths[i]) for i, c in enumerate(cols))
    print(line)
    print("-" * len(line))
    for r in rows:
        print("  ".join(str(v).ljust(widths[i]) for i, v in enumerate(r)))

ROOT = os.environ.get("LAKE_ROOT", "data")
GOLD = os.path.join(ROOT, "gold")


def build(con):
    con.execute("CREATE SCHEMA IF NOT EXISTS gold")

    con.execute("""
        CREATE OR REPLACE TABLE gold.national_quarter AS
        SELECT year, quarter,
               count(*)                                        AS tiles,
               sum(tests)                                      AS tests,
               round(avg(down_mbps), 1)                        AS avg_down_mbps,
               round(avg(up_mbps), 1)                          AS avg_up_mbps,
               round(avg(latency_ms), 1)                       AS avg_latency_ms,
               round(quantile_cont(down_mbps, 0.5), 1)         AS median_down_mbps
        FROM silver.tiles
        GROUP BY year, quarter ORDER BY year, quarter
    """)

    con.execute("""
        CREATE OR REPLACE TABLE gold.city_quarter AS
        SELECT city, year, quarter,
               count(*)                                 AS tiles,
               sum(tests)                               AS tests,
               round(sum(down_mbps * tests) / sum(tests), 1) AS avg_down_mbps,
               round(sum(latency_ms * tests) / sum(tests), 1) AS avg_latency_ms
        FROM silver.tiles
        GROUP BY city, year, quarter ORDER BY city, year, quarter
    """)

    con.execute("""
        CREATE OR REPLACE TABLE gold.city_latest AS
        WITH latest AS (SELECT max(year * 10 + quarter) AS k FROM silver.tiles),
        cur AS (
            SELECT c.* FROM gold.city_quarter c
            JOIN latest l ON c.year * 10 + c.quarter = l.k
        ),
        prev AS (
            SELECT c.* FROM gold.city_quarter c
            JOIN latest l ON c.year * 10 + c.quarter = l.k - 10
        )
        SELECT cur.city, cur.year, cur.quarter,
               cur.tests,
               cur.avg_down_mbps,
               cur.avg_latency_ms,
               round(cur.avg_down_mbps - prev.avg_down_mbps, 1) AS down_change_yoy,
               round(cur.avg_latency_ms - prev.avg_latency_ms, 1) AS latency_change_yoy
        FROM cur LEFT JOIN prev USING (city)
        ORDER BY cur.avg_down_mbps DESC
    """)


def main():
    os.makedirs(GOLD, exist_ok=True)
    con = duckdb.connect(os.path.join(ROOT, "silver", "lake.duckdb"))
    build(con)
    for name in ("national_quarter", "city_latest"):
        print(f"--- gold.{name} ---")
        show(con, f"SELECT * FROM gold.{name}")
    con.execute(f"COPY gold.national_quarter TO '{os.path.join(GOLD, 'national_quarter.parquet')}' (FORMAT PARQUET)")
    con.execute(f"COPY gold.city_quarter TO '{os.path.join(GOLD, 'city_quarter.parquet')}' (FORMAT PARQUET)")
    con.execute(f"COPY gold.city_latest TO '{os.path.join(GOLD, 'city_latest.parquet')}' (FORMAT PARQUET)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
