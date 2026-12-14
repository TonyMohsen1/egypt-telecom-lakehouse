#!/usr/bin/env python3
"""
Builds silver.tiles from the bronze parquet files.

Dedupes on (quadkey, year, quarter), converts kbps to Mbps once, keeps only the
tiles whose centre is inside Egypt, and gives each one the nearest city within
80 km. Anything further out becomes مناطق أخرى.

The country filter sits here and not in bronze on purpose: bronze lands a box,
which is cheap and needs no geometry. The border needs the polygon in
reference/egypt_boundary.geojson plus DuckDB's spatial extension, and it belongs
with the other decisions (units, dedupe, city labels) so there is one place to
change. quality/checks.py tests the same boundary, so a regression fails the build
instead of quietly shipping wrong numbers again.
"""
import os
import sys

import duckdb

HERE = os.path.dirname(os.path.abspath(__file__))
BOUNDARY = os.path.join(HERE, "..", "reference", "egypt_boundary.geojson")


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
BRONZE = os.path.join(ROOT, "bronze", "source=ookla", "type=mobile",
                      "year=*", "quarter=*", "egypt_tiles.parquet")
SILVER = os.path.join(ROOT, "silver")

CITIES = [
    ("القاهرة", 30.0444, 31.2357), ("الجيزة", 30.0131, 31.2089),
    ("الإسكندرية", 31.2001, 29.9187), ("بورسعيد", 31.2653, 32.3019),
    ("السويس", 29.9668, 32.5498), ("الإسماعيلية", 30.5965, 32.2715),
    ("دمياط", 31.4165, 31.8133), ("المنصورة", 31.0409, 31.3785),
    ("طنطا", 30.7865, 31.0004), ("الزقازيق", 30.5877, 31.5020),
    ("بنها", 30.4660, 31.1848), ("كفر الشيخ", 31.1107, 30.9388),
    ("دمنهور", 31.0341, 30.4682), ("شبين الكوم", 30.5543, 31.0090),
    ("الفيوم", 29.3084, 30.8428), ("بني سويف", 29.0661, 31.0994),
    ("المنيا", 28.1099, 30.7503), ("أسيوط", 27.1809, 31.1837),
    ("سوهاج", 26.5591, 31.6957), ("قنا", 26.1551, 32.7160),
    ("الأقصر", 25.6872, 32.6396), ("أسوان", 24.0889, 32.8998),
    ("الغردقة", 27.2579, 33.8116), ("شرم الشيخ", 27.9158, 34.3300),
    ("مرسى مطروح", 31.3543, 27.2373), ("العريش", 31.1316, 33.7984),
]


def load_spatial(con):
    """spatial does the point-in-polygon test. It installs itself once, then caches."""
    try:
        con.execute("LOAD spatial;")
    except duckdb.Error:
        print("installing the DuckDB spatial extension (first run only)")
        con.execute("INSTALL spatial; LOAD spatial;")


def build(con):
    con.execute("CREATE SCHEMA IF NOT EXISTS silver")
    con.execute("CREATE TABLE IF NOT EXISTS city_ref (city VARCHAR, lat DOUBLE, lon DOUBLE)")
    con.execute("DELETE FROM city_ref")
    con.executemany("INSERT INTO city_ref VALUES (?,?,?)", CITIES)

    # Egypt's true outline, from the committed GeoJSON. One row, one geometry.
    con.execute("CREATE OR REPLACE TABLE egypt_boundary AS SELECT geom FROM ST_Read(?)",
                [BOUNDARY])
    con.execute(f"""
        CREATE OR REPLACE TABLE silver.tiles AS
        WITH raw AS (
            SELECT *,
                   row_number() OVER (
                       PARTITION BY quadkey, source_year, source_quarter
                       ORDER BY ingest_ts_utc DESC
                   ) AS rn
            FROM read_parquet('{BRONZE}')
        ),
        clean AS (
            SELECT quadkey,
                   source_year            AS year,
                   source_quarter         AS quarter,
                   tile_x                 AS lon,
                   tile_y                 AS lat,
                   avg_d_kbps / 1000.0    AS down_mbps,
                   avg_u_kbps / 1000.0    AS up_mbps,
                   avg_lat_ms             AS latency_ms,
                   tests,
                   devices,
                   source_url,
                   ingest_ts_utc
            FROM raw
            WHERE rn = 1 AND quadkey IS NOT NULL
        ),
        -- Bronze landed a rectangle: its north-east corner is the Negev, Gaza,
        -- southern Jordan and north-west Saudi Arabia, and the east side runs out
        -- over the Red Sea. A tile counts as Egyptian when its centre is inside
        -- the country polygon. 23% of the bronze tiles fail this test.
        egypt AS (
            SELECT quadkey, year, quarter, lon, lat, down_mbps, up_mbps, latency_ms,
                   tests, devices, source_url, ingest_ts_utc
            FROM clean
            WHERE ST_Contains((SELECT geom FROM egypt_boundary), ST_Point(lon, lat))
        ),
        nearest AS (
            SELECT c.*, r.city,
                   111.32 * sqrt(
                       pow(c.lat - r.lat, 2) +
                       pow((c.lon - r.lon) * cos(radians(r.lat)), 2)
                   ) AS dist_km
            FROM egypt c
            CROSS JOIN city_ref r
            QUALIFY row_number() OVER (
                PARTITION BY c.quadkey, c.year, c.quarter ORDER BY dist_km
            ) = 1
        )
        SELECT quadkey, year, quarter, lon, lat,
               down_mbps, up_mbps, latency_ms, tests, devices,
               CASE WHEN dist_km <= 80 THEN city ELSE 'مناطق أخرى' END AS city,
               round(dist_km, 1) AS dist_to_city_km,
               source_url, ingest_ts_utc
        FROM nearest
    """)
    n = con.execute("SELECT count(*) FROM silver.tiles").fetchone()[0]
    con.execute(f"""
        COPY (SELECT * FROM silver.tiles ORDER BY year, quarter)
        TO '{os.path.join(SILVER, 'tiles')}'
        (FORMAT PARQUET, PARTITION_BY (year, quarter), OVERWRITE_OR_IGNORE)
    """)
    return n


def report_dropped(con):
    """Print what the country filter threw away, so it is never invisible."""
    con.execute("CREATE OR REPLACE TEMP TABLE bronze_tiles AS SELECT * FROM read_parquet(?)",
                [BRONZE])
    total, outside = con.execute("""
        SELECT count(*),
               count(*) FILTER (WHERE NOT ST_Contains(
                   (SELECT geom FROM egypt_boundary), ST_Point(tile_x, tile_y)))
        FROM bronze_tiles
    """).fetchone()
    kept = total - outside
    print(f"country filter: kept {kept:,} of {total:,} bronze tiles "
          f"({outside:,} dropped as outside Egypt, {100.0 * outside / total:.1f}%)")


def main():
    os.makedirs(SILVER, exist_ok=True)
    con = duckdb.connect(os.path.join(SILVER, "lake.duckdb"))
    load_spatial(con)
    n = build(con)
    report_dropped(con)
    print(f"silver.tiles rows: {n:,}")
    show(con, """
        SELECT year, quarter, count(*) AS tiles, sum(tests) AS tests,
               round(avg(down_mbps),1) AS down_mbps,
               round(avg(latency_ms),1) AS latency_ms
        FROM silver.tiles GROUP BY 1,2 ORDER BY 1,2
    """)
    return 0


if __name__ == "__main__":
    sys.exit(main())
