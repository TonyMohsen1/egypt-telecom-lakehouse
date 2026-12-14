#!/usr/bin/env python3
"""
Rebuild reference/egypt_boundary.geojson from Natural Earth.

You do not need to run this to use the project: the output file is committed.
Run it only if you want to refresh the boundary or check where it came from.

    python reference/build_egypt_boundary.py

Source: Natural Earth 10m admin-0 countries (public domain, no attribution
required, but it is credited in the README anyway). Natural Earth draws the
Egypt-Sudan border on the 22nd parallel, so the Halaib Triangle is part of the
Egypt polygon and Bir Tawil is not. That is the whole reason for pinning a
version here instead of testing against whatever a map API returns today.
"""
import json
import os
import sys
import urllib.request

import duckdb

NE_URL = ("https://naciscdn.org/naturalearth/10m/cultural/"
          "ne_10m_admin_0_countries.zip")
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "egypt_boundary.geojson")
CACHE = os.path.join(HERE, ".cache")


def main():
    os.makedirs(CACHE, exist_ok=True)
    zip_path = os.path.join(CACHE, "ne_10m_admin_0_countries.zip")
    if not os.path.exists(zip_path):
        print(f"downloading {NE_URL}")
        urllib.request.urlretrieve(NE_URL, zip_path)

    con = duckdb.connect()
    con.execute("INSTALL spatial; LOAD spatial;")
    # GDAL reads straight out of the zip through /vsizip/, no unzip step.
    shp = f"/vsizip/{zip_path}/ne_10m_admin_0_countries.shp"
    geom = con.execute("""
        SELECT ST_AsGeoJSON(ST_MakeValid(geom))
        FROM ST_Read(?)
        WHERE ADM0_A3 = 'EGY'
    """, [shp]).fetchone()[0]

    feature = {
        "type": "FeatureCollection",
        "features": [{
            "type": "Feature",
            "properties": {
                "name": "Egypt",
                "name_ar": "مصر",
                "iso_a3": "EGY",
                "source": "Natural Earth 10m admin-0 countries (public domain)",
                "source_url": NE_URL,
                "note": ("Country boundary used to keep only Egyptian tiles. "
                         "Natural Earth puts the Halaib Triangle in Egypt and "
                         "Bir Tawil outside it."),
            },
            "geometry": json.loads(geom),
        }],
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(feature, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {OUT} ({os.path.getsize(OUT):,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
