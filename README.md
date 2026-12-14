# Egypt mobile network lakehouse

I wanted to know one thing: between the last quarter of 2024 and the third quarter of
2026, did Egypt's mobile networks actually get faster for people using them, or did the
headline numbers just look better?

They got faster. Average download over Egypt's tiles went from 28.3 to 46.9 Mbps. The
median tile went from 22.4 to 38.2, so it wasn't only the best cells pulling the average
up. Upload went 8.8 to 12.6 Mbps. Latency barely moved: 39.4 to 37.5 ms, and it got worse
before it got better.

The thing I didn't expect was the Red Sea. Hurghada averages 81 ms and Sharm El Sheikh 73,
against 31 in Cairo, on download speeds that are above the national average. The coast has
fast radios and a bad path back to the rest of the internet.

Source is Ookla Open Data, the mobile tiles, eight quarters, 984k speedtests after
filtering. Everything below is computed from the parquet files in `data/`, which the
pipeline rebuilds from the public bucket.

## Why DuckDB

Because the whole country is 166k rows. A Spark cluster for this would be a costume. DuckDB
reads the parquet files in place, does the window functions and the point-in-polygon test
without a server, and the whole pipeline runs in seconds on a laptop. I would
reach for Spark or Athena if I were processing the global file, which is what you have to
download to get one country out of it. That part is the real cost and I'll come back to it.

The one non-obvious dependency: DuckDB's `spatial` extension, which installs itself the
first time `transform/silver_tiles.py` runs and is cached after that.

## What was annoying

Ookla publishes one global parquet file per quarter. There is no country column, only
`tile_x` and `tile_y`, so you download the world to keep a rectangle around Egypt. Fine
once. Annoying eight times.

A "tile" is a zoom-16 quadkey, about 600 m across, holding the average of every Speedtest
taken inside it. It is a geography, not a city and not a person. So "how fast is Cairo" is
a question the data cannot answer directly. I had to invent a rule: nearest of 26 city
reference points, capped at 80 km, everything else falls into one residual bucket. It is a
judgement call and it is one line of SQL you can argue with.

Test counts per tile run from 1 to 2,717, and the median tile has 2. Most of the map is
thin evidence: 71% of the tile-quarters here hold fewer than five tests. So an average over
tiles and an average over tests describe two different countries. I use the per-tile average
for the national number, because the question I care about is what a place looks like on the
map, and I say which one I used. In 2026 Q3 the per-tile average is 46.9 Mbps and the
test-weighted average is 54.5.

## The border bug

My first version selected Egypt with a bounding box: longitude 24.7 to 36.9, latitude 22.0
to 31.7. Egypt is not a rectangle. That box contains the Negev, Gaza, southern Jordan,
north-west Saudi Arabia and a wide strip of the Red Sea, and I shipped it without looking
at a map.

49,720 of the 215,865 tiles it landed, 23% of the tiles and 49% of the speedtests, had
their centre outside Egypt:

| Where the tiles actually were | Tiles | Speedtests | Avg download |
| --- | ---: | ---: | ---: |
| Saudi Arabia | 18,728 | 716,516 | 100.9 |
| Israel | 13,697 | 78,232 | 100.1 |
| Jordan | 8,595 | 33,299 | 63.6 |
| Palestine | 4,384 | 26,399 | 37.3 |
| Open water | 4,291 | 90,252 | 56.0 |
| Libya | 25 | 44 | 18.3 |

Those tiles were much faster than Egypt's, so the old national numbers were flattering. The
2026 Q3 average was 58.6 Mbps. It is 46.9. Upload was 13.6, it is 12.6. The trend is
steeper than I first reported, not flatter (+66% over the eight quarters instead of +57%),
because the first quarter was the most contaminated one.

Three findings I had to withdraw:

- "Other areas" was mostly not Egypt. It averaged 100.3 Mbps on 43,237 tests and I wrote
  about it as if it said something about rural Egypt. It was Saudi Arabia and the Red Sea.
  It is now 77.8 Mbps on 6,173 tests, 4% of the quarter instead of 23%.
- Arish was the fastest-improving group I had (+38.9 Mbps). Those tiles were in Israel. On
  Egyptian tiles only, Arish is the slowest group in the country at 27.5 Mbps.
- Sharm's latency looked like 57 ms because Jordanian and Israeli tiles inside the 80 km
  radius were averaging into it. It is 73 ms.

The fix is a point-in-polygon test on each tile's centre against
`reference/egypt_boundary.geojson`, a Natural Earth 10m country boundary. Bronze still lands
a rectangle on purpose, because a box filter is one comparison per row and needs no
geometry library, and the real border is applied in silver where the tiles get typed and
labelled. `quality/checks.py` now asserts that zero tiles outside Egypt survive that step,
so the same mistake fails the build next time instead of shipping.

The rule has a cost I should state: a tile whose centre falls in the water is dropped even
when half of it is on the beach. Using the tile footprint instead of the centre keeps 1,475
more tiles and 0.5% of tests, and moves the 2026 Q3 average from 46.9 to 47.1. So it does
not change any conclusion here, but it is a bias and it works against coastal cells.

## How it's built

Three layers, and each one exists because I kept wanting to change a decision without
re-running a download.

```
Ookla Open Data (public S3, one global parquet per quarter)
        |
BRONZE  data/bronze/.../egypt_tiles.parquet
        what I downloaded, untouched, plus the URL and the UTC time it landed
        |
SILVER  silver.tiles
        only tiles inside Egypt, deduped on (quadkey, year, quarter),
        kbps converted to Mbps once, nearest city within 80 km
        |
GOLD    national_quarter, city_quarter, city_latest
        the three tables a chart or a dashboard reads
```

`ingest/bronze_ookla.py` downloads and filters, and never rewrites a partition it already
has, so a rerun costs one `count(*)` per file. `transform/silver_tiles.py` is the only place
units change and the only place that decides what counts as Egypt. `transform/gold_market.py`
builds the three small tables: 8 rows, 216 rows, 27 rows. `quality/checks.py` is the gate
and exits non-zero. Charts come from gold only.

## The numbers

| Quarter | Tiles | Speedtests | Avg down | Median down | Avg up | Avg latency |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2024 Q4 | 21,425 | 115,840 | 28.3 | 22.4 | 8.8 | 39.4 |
| 2025 Q1 | 16,384 | 86,735 | 32.9 | 26.4 | 9.9 | 41.0 |
| 2025 Q2 | 19,244 | 121,409 | 41.4 | 32.1 | 11.6 | 38.0 |
| 2025 Q3 | 20,494 | 133,606 | 38.9 | 31.0 | 11.6 | 39.9 |
| 2025 Q4 | 20,372 | 118,391 | 37.8 | 29.8 | 11.0 | 41.1 |
| 2026 Q1 | 22,308 | 133,215 | 40.5 | 32.4 | 11.7 | 39.2 |
| 2026 Q2 | 22,506 | 131,979 | 43.7 | 34.8 | 12.4 | 37.0 |
| 2026 Q3 | 23,412 | 142,801 | 46.9 | 38.2 | 12.6 | 37.5 |

Mbps and ms. 166,145 tile-quarter rows, 983,976 speedtests.

![Download and upload by quarter](charts/01_national_speed_trend.png)

![Latency by quarter](charts/02_national_latency_trend.png)

![Tiles and tests per tile](charts/03_coverage_and_sample_depth.png)

Cities in the latest quarter, both charts sorted the same way:

![Download and latency by city, 2026 Q3](charts/04_city_ranking_2026q3.png)

![Year-on-year change by city](charts/05_city_yoy_change.png)

26 of 27 groups improved year on year. Luxor gained the most (+51.0 Mbps, and its 116.3
average is the highest in the country, on 2,070 tests so I wouldn't bet a decision on it),
then Aswan (+29.3) and the residual group (+20.8). Cairo +15.5, Alexandria +10.3, Giza
+8.6. Arish is the only fall, -2.7 Mbps on 178 tests, which is not enough data to call a
decline.

## What I'd do differently

Download once, keep the world. I filter at ingest, which means the bronze layer is already
a decision. If I were doing this again I'd land the raw global file for the quarters I care
about in cheap object storage and do every cut downstream. Then the border bug would have
been a rebuild, not a redownload.

Put the boundary in from day one. A rectangle is not a country and I knew that.

Carry an English city name through silver. Right now the gold tables store Arabic and the
chart script holds a mapping. It works and it's in the wrong place.

Get the operator and technology split, which this source does not have. Everything here is
"the network", and that hides the interesting question, which is whether the gains came from
new spectrum, more sites, or backhaul.

## Running it

Python 3.10+ and one dependency.

```bash
pip install -r requirements.txt
python ingest/bronze_ookla.py     # download 8 quarters and filter (needs internet, minutes)
python transform/silver_tiles.py  # country filter, dedupe, units, city labels
python transform/gold_market.py   # the three gold tables
python quality/checks.py          # must print ALL CHECKS PASSED
python charts/make_charts.py      # optional, regenerates the five PNGs
```

`data/` is not committed. It is reproducible from the public source and the licence does not
let me redistribute it. The PNGs are committed so you can see the result without running
anything. Set `LAKE_ROOT` to build somewhere other than `./data`.

`reference/build_egypt_boundary.py` regenerates the boundary file from Natural Earth if you
want to check where it came from. You don't need it to run the pipeline.

## Limits

Tiles are not people. A tile is an aggregate of tests that happened to be taken inside a
600 m square, so tile counts say nothing about population or coverage.

Small groups are noise. Anything under about 5,000 tests in a quarter (that is 22 of the 27
groups in the latest one, drawn pale in the charts) should be read as a direction, not a
number.

The residual group is still a mix. 4.3% of tests fall outside the 80 km city radius and
average 77.8 Mbps, faster than every city except Luxor. Probably a rural tile only exists
where enough tests happened and where a recent deployment reached, but this data cannot
separate that from real performance, so I call it what it is: a residual.

No carrier or 4G/5G split in the public tiles, so none of this can be attributed to a
specific operator's investment.

Quarters trail the present, since a quarter's file only appears after it closes.

## Credit

Speedtest data by Ookla, CC BY-NC-SA 4.0, non-commercial with attribution.
<https://registry.opendata.aws/speedtest-global-performance/>

Country boundary from Natural Earth, public domain. <https://www.naturalearthdata.com/>
