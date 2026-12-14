# Egypt Mobile Network Lakehouse

A three-layer lakehouse over public Ookla Speedtest data, built with DuckDB and Parquet,
that tracks how Egypt's mobile networks actually performed for users across eight
quarters (2024 Q4 to 2026 Q3).

**The question.** Egypt's operators spent 2025 and 2026 adding capacity and spectrum. Did
download speed, upload speed and latency improve for the typical user, and did every part
of the country share in it?

**The short answer.** Download speed rose 57% nationally and the median tile rose 69%.
Latency fell 3 ms. Every one of the 26 cities tracked improved year on year, and the
largest gains came from outside the big cities. The exception is responsiveness on the
Red Sea coast, which barely moved.

1.93M speedtests · 215,865 tile-quarter rows · 8 quarters · 27 geographic groups · one
dependency (`duckdb`) for the whole pipeline

---

## Key findings

- **Average download across Egypt's tiles rose from 37.4 to 58.6 Mbps** between 2024 Q4
  and 2026 Q3, **+57%**. The median tile rose from 23.6 to 39.9 Mbps, **+69%**: the
  improvement reached typical tiles, not only the fastest ones.
- **Upload rose from 9.9 to 13.6 Mbps (+37%)**, the weakest of the three metrics. Upstream
  capacity is the binding constraint on a mobile network that now sells video calls and
  cloud backup.
- **Average latency fell from 40.4 to 37.4 ms**, after peaking at 42.4 ms in 2025 Q1.
- **In the last year alone, download rose 17.9%** (49.7 to 58.6 Mbps), so the trend had not
  flattened when the data ends.
- **Every group improved year on year, and the biggest gains were outside the big cities:**
  +55.7 Mbps in the residual "Other areas" group, +51.0 in Luxor, +38.9 in Arish, against
  +15.5 in Cairo, +10.3 in Alexandria and +8.6 in Giza.
- **Absolute speed still favours the cities:** Cairo 59.5, Giza 55.1, Alexandria 51.2 Mbps.
  The slowest groups are Fayoum (38.8), Damanhour (39.7) and Zagazig (41.6).
- **Latency is a geography story, not a speed story.** Cairo, Giza and Alexandria sit at
  30-31 ms and the Delta and canal cities at 36-41 ms, while Hurghada averages 80.8 ms and
  Sharm El Sheikh 57.2 ms on download speeds of 56.9 and 65.3 Mbps.
- **Coverage and sample depth moved in opposite directions:** tiles held between 23k and 29k
  while speedtests per tile fell from 11.7 to 6.5, so later quarters rest on thinner
  evidence per tile. That is a real limit on the precision of the newest numbers, and it is
  why the charts below show sample size next to every ranking.

### National trend

![National mobile download and upload speed by quarter](charts/01_national_speed_trend.png)

| Quarter | Tiles | Speedtests | Avg download (Mbps) | Median download (Mbps) | Avg upload (Mbps) | Avg latency (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2024 Q4 | 28,957 | 337,445 | 37.4 | 23.6 | 9.9 | 40.4 |
| 2025 Q1 | 23,128 | 244,558 | 43.6 | 27.4 | 11.1 | 42.4 |
| 2025 Q2 | 25,658 | 255,038 | 49.8 | 32.4 | 12.4 | 39.2 |
| 2025 Q3 | 26,552 | 246,859 | 49.7 | 31.8 | 12.7 | 40.2 |
| 2025 Q4 | 26,910 | 237,130 | 49.6 | 30.4 | 12.2 | 41.3 |
| 2026 Q1 | 27,927 | 228,416 | 51.6 | 33.8 | 12.9 | 39.0 |
| 2026 Q2 | 28,039 | 192,590 | 55.6 | 36.2 | 13.6 | 37.2 |
| 2026 Q3 | 28,694 | 186,682 | 58.6 | 39.9 | 13.6 | 37.4 |

Totals: 215,865 tile-quarter rows and 1,928,718 speedtests.

![National average latency by quarter](charts/02_national_latency_trend.png)

### Where the improvement happened

![Download speed and latency by city, 2026 Q3](charts/04_city_ranking_2026q3.png)

![Year-on-year change in download speed by city](charts/05_city_yoy_change.png)

### Coverage against sample depth

![Tiles covered and tests per tile by quarter](charts/03_coverage_and_sample_depth.png)

---

## Architecture

```
Ookla Open Data  (public S3, one global parquet file per quarter)
        |
        v
BRONZE  data/bronze/source=ookla/type=mobile/year=YYYY/quarter=Q/egypt_tiles.parquet
        Published columns untouched, filtered to Egypt's bounding box,
        plus source_url and ingest_ts_utc on every row.
        |
        v
SILVER  silver.tiles  (DuckDB table, mirrored to partitioned parquet)
        Deduplicated on (quadkey, year, quarter), units normalised to Mbps,
        every tile labelled with its nearest city within 80 km.
        |
        v
GOLD    gold.national_quarter  |  gold.city_quarter  |  gold.city_latest
        Small, wide, report-ready. Nothing downstream reads silver directly.
```

| Layer | Object | Grain | Rows | Built by |
| --- | --- | --- | --- | --- |
| Bronze | `data/bronze/.../egypt_tiles.parquet` | one published tile row per quarter | 215,865 across 8 files | `ingest/bronze_ookla.py` |
| Silver | `silver.tiles` | one tile per quarter | 215,865 | `transform/silver_tiles.py` |
| Gold | `gold.national_quarter` | one row per quarter | 8 | `transform/gold_market.py` |
| Gold | `gold.city_quarter` | city x quarter, test-weighted | 216 | `transform/gold_market.py` |
| Gold | `gold.city_latest` | one row per city, latest quarter + YoY | 27 | `transform/gold_market.py` |

### What each layer guarantees

- **Bronze is raw and idempotent.** One file per partition, never rewritten. Re-running the
  ingest costs a `count(*)` per existing partition and nothing else. A quarter that will not
  download fails the run instead of leaving a silent gap.
- **Silver is the only place units change.** Ookla publishes kbps; `silver` divides once and
  names the result `down_mbps`. Nothing downstream re-derives units, so a number cannot drift
  between tables.
- **Gold is what a report reads.** Three tables of 8, 216 and 27 rows. A dashboard, a
  notebook or a chart loads them in milliseconds without touching 215k rows of tiles.

## Design decisions

**Deduplicate on the natural key, newest ingest wins.** A quarter can be re-downloaded; the
pipeline keeps one row per `(quadkey, year, quarter)` using `row_number()` over
`ingest_ts_utc DESC`. The `quality/checks.py` gate then proves there are no duplicates left,
so a bug in the window cannot pass quietly.

**Provenance on every row.** Each tile carries the S3 URL it came from and the UTC timestamp
of the run that wrote it. Any figure in this README can be traced back to a file and a run
without re-running anything.

**City labels are an explicit approximation.** Ookla tiles are geographies, not
municipalities, so "city" is defined as the nearest of 26 reference points, capped at 80 km,
with everything further out falling into one residual group. That rule is visible in
`transform/silver_tiles.py` and reversible; 23.2% of the latest quarter's tests fall outside
the radius, which is why "Other areas" appears in every ranking rather than being dropped.

**Two weightings, both stated.** City averages are weighted by speedtests, because a city
with 700 tests and one with 39,000 should not count the same. The national table averages
over tiles, which is the right grain for "what does a place look like on the map". They
disagree: in 2026 Q3 the per-tile average is 58.6 Mbps and the test-weighted average is
64.6 Mbps. The README quotes the per-tile figure and says so, instead of picking whichever
number is larger.

**A quality gate that fails the build.** `quality/checks.py` asserts no null keys, no
duplicate tiles, positive speeds, plausible latency, a city label on every tile, and at
least 10,000 tiles in every quarter. It exits non-zero, so it can sit in front of anything.

## Repository layout

```
.
├── ingest/bronze_ookla.py      # pull Egypt's tiles from Ookla Open Data
├── transform/silver_tiles.py   # clean, dedupe, convert units, label cities
├── transform/gold_market.py    # build the three report tables
├── quality/checks.py           # data-quality gate, non-zero exit on failure
├── sql/queries.sql             # the questions this project answers
├── charts/make_charts.py       # renders every figure in this README from gold
├── charts/*.png                # committed output, so the results are readable without a run
├── requirements.txt
└── data/                       # not in git: rebuilt from the public source
```

## Running it

Python 3.10 or newer. One dependency for the pipeline.

```bash
pip install -r requirements.txt

python ingest/bronze_ookla.py     # download and filter 8 quarters (needs internet, ~minutes)
python transform/silver_tiles.py  # silver.tiles + partitioned parquet
python transform/gold_market.py   # the three gold tables
python quality/checks.py          # must print ALL CHECKS PASSED
python charts/make_charts.py      # optional: regenerate the figures
```

The first step reads each quarter's global parquet file from the public Ookla bucket and
keeps only Egypt's bounding box, so it downloads considerably more than the repo ever holds.
The other steps run locally and finish in seconds.

`data/` is not in the repository: the pipeline is reproducible from the source, and the
data is licensed for non-commercial use only. The charts are committed so a reader can see
the result without running anything.

Set `LAKE_ROOT` to build the lake somewhere other than `./data`.

## Data

**Source:** [Ookla Open Data, Speedtest Global Performance](https://registry.opendata.aws/speedtest-global-performance/),
the `mobile` tiles. A tile is a zoom-16 quadkey, roughly 600 m across, holding the average
download, upload and latency of the speedtests taken inside it. Aggregated at the tile
level, so no individual test is exposed.

**Coverage:** 8 quarters, 2024 Q4 to 2026 Q3, Egypt only (longitude 24.7-36.9, latitude
22.0-31.7). Between 23,128 and 28,957 tiles per quarter, 1.93M speedtests in total.

**Licence:** CC BY-NC-SA 4.0, non-commercial with attribution. No data is redistributed in
this repository.

## Limitations

- **Tile averages are not user measurements.** Each row is already an aggregate of the tests
  in that ~600 m cell, so a "tile" is not a person and tile counts do not measure population
  or coverage quality directly.
- **Small groups are noisy.** Luxor averages 56.5 Mbps in 2026 Q1 and 116.3 Mbps two quarters
  later on roughly 300 tiles and 1,000-2,000 tests. Anything under about 5,000 tests is
  indicative only, which is why those bars are drawn pale.
- **"Other areas" is heterogeneous.** 23.2% of tests fall outside the 80 km city radius, and
  that bucket averages 100.3 Mbps, faster than every city except Luxor. The most likely
  explanation is that a rural tile only exists where enough tests happened and where a recent
  deployment reached, but this dataset cannot separate that from real performance, so the
  group is reported as a residual and not as "rural Egypt".
- **No carrier, device or technology split.** Ookla's public tiles do not break results down
  by operator or by 4G/5G, so none of these gains can be attributed to a specific network
  investment. That would need a different source.
- **Sample depth is falling.** Tests per tile halved over the period while tile coverage held,
  so the newest quarter is the least certain one in the series.
- **Quarter boundaries are calendar quarters**, and a quarter's file appears only after it
  closes, so the series always trails the present.

## Next steps

- Add the `fixed` tiles and compare mobile against fixed broadband in the same cities.
- Carry a `city_en` column through silver so the gold tables are English-readable without a
  display mapping in the chart layer.
- Orchestrate the quarterly refresh with Airflow or Prefect, refreshing only the new
  partition, and run `quality/checks.py` as the gate before publishing.
- Attribute the gains by operator and by radio technology, which needs a source with that
  dimension.
- Publish `gold.city_quarter` behind a small dashboard so the series updates itself.

## Attribution

Speedtest data by Ookla, used under CC BY-NC-SA 4.0.
<https://registry.opendata.aws/speedtest-global-performance/>
