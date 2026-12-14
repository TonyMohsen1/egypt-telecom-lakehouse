#!/usr/bin/env python3
"""Data-quality gate. Fails loudly if the data stops looking like the data."""
import os
import sys

import duckdb

ROOT = os.environ.get("LAKE_ROOT", "data")
MIN_TILES_PER_QUARTER = 10_000

CHECKS = [
    ("no null quadkeys", "SELECT count(*) FROM silver.tiles WHERE quadkey IS NULL", 0),
    ("no duplicate tiles", """
        SELECT count(*) FROM (
            SELECT quadkey, year, quarter FROM silver.tiles
            GROUP BY 1,2,3 HAVING count(*) > 1
        )""", 0),
    ("download speeds are positive", "SELECT count(*) FROM silver.tiles WHERE down_mbps <= 0", 0),
    ("latency is plausible", "SELECT count(*) FROM silver.tiles WHERE latency_ms < 0 OR latency_ms > 5000", 0),
    ("every tile has a city", "SELECT count(*) FROM silver.tiles WHERE city IS NULL", 0),
]


def main():
    con = duckdb.connect(os.path.join(ROOT, "silver", "lake.duckdb"))
    failures = 0
    for name, sql, expected in CHECKS:
        got = con.execute(sql).fetchone()[0]
        ok = got == expected
        failures += 0 if ok else 1
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {got} (expected {expected})")

    thin = con.execute("""
        SELECT year, quarter, count(*) AS tiles FROM silver.tiles
        GROUP BY 1,2 HAVING count(*) < ? ORDER BY 1,2
    """, [MIN_TILES_PER_QUARTER]).fetchall()
    if thin:
        failures += 1
        print(f"FAIL  quarters with fewer than {MIN_TILES_PER_QUARTER:,} tiles: {thin}")
    else:
        print(f"PASS  every quarter has at least {MIN_TILES_PER_QUARTER:,} tiles")

    print("ALL CHECKS PASSED" if failures == 0 else f"{failures} CHECK(S) FAILED")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
