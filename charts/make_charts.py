#!/usr/bin/env python3
"""
Draws the five charts in the README from the gold parquet files.

    python charts/make_charts.py

City names are stored in Arabic in gold, so the English labels live here. That
mapping belongs in silver really, see the README.
"""
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "data" / "gold"
OUT = Path(__file__).resolve().parent

CITY_EN = {
    "القاهرة": "Cairo", "الجيزة": "Giza", "الإسكندرية": "Alexandria",
    "بورسعيد": "Port Said", "السويس": "Suez", "الإسماعيلية": "Ismailia",
    "دمياط": "Damietta", "المنصورة": "Mansoura", "طنطا": "Tanta",
    "الزقازيق": "Zagazig", "بنها": "Banha", "كفر الشيخ": "Kafr El Sheikh",
    "دمنهور": "Damanhour", "شبين الكوم": "Shibin El Kom", "الفيوم": "Fayoum",
    "بني سويف": "Beni Suef", "المنيا": "Minya", "أسيوط": "Asyut",
    "سوهاج": "Sohag", "قنا": "Qena", "الأقصر": "Luxor", "أسوان": "Aswan",
    "الغردقة": "Hurghada", "شرم الشيخ": "Sharm El Sheikh",
    "مرسى مطروح": "Marsa Matrouh", "العريش": "Arish", "مناطق أخرى": "Other areas",
}

BLUE = "#2166ac"
GREY = "#7f7f7f"
THIN = "#b8cbe0"   # bars for groups with too few tests to lean on
WARN = "#c0504d"
SRC = "Source: Ookla Open Data, mobile tiles."
THIN_NOTE = "Source: Ookla Open Data, mobile tiles. Pale bars: under 5,000 speedtests in the quarter."

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#999999",
    "axes.grid": True,
    "axes.grid.axis": "y",
    "grid.color": "#dddddd",
    "grid.linewidth": 0.7,
    "legend.frameon": False,
})


def load(name):
    return duckdb.sql(f"SELECT * FROM read_parquet('{GOLD / (name + '.parquet')}')").df()


def qlabels(df):
    return [f"{y} Q{q}" for y, q in zip(df.year, df.quarter)]


def save(fig, name, note=SRC):
    fig.tight_layout(rect=(0, 0.06, 1, 0.97))
    fig.text(0.01, 0.012, note, fontsize=7, color=GREY)
    fig.savefig(OUT / name, dpi=170, bbox_inches="tight")
    plt.close(fig)
    print("charts/" + name)


def main():
    nq = load("national_quarter").sort_values(["year", "quarter"]).reset_index(drop=True)
    cl = load("city_latest")
    x = range(len(nq))
    labels = qlabels(nq)

    # 1. speeds
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    ax.plot(x, nq.avg_down_mbps, "o-", color=BLUE, lw=1.8, ms=4, label="average download")
    ax.plot(x, nq.median_down_mbps, "s--", color=BLUE, lw=1.2, ms=3, alpha=0.6,
            label="median download")
    ax.plot(x, nq.avg_up_mbps, "o-", color=GREY, lw=1.5, ms=4, label="average upload")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels)
    ax.set_ylabel("Mbps")
    ax.set_ylim(0, None)
    ax.set_title("National average by quarter", loc="left")
    ax.legend(loc="upper left")
    for col, colour in (("avg_down_mbps", BLUE), ("avg_up_mbps", GREY)):
        ax.annotate(f"{nq[col].iloc[-1]:.1f}", (len(nq) - 1, nq[col].iloc[-1]),
                    xytext=(6, 0), textcoords="offset points", color=colour, fontsize=8)
    save(fig, "01_national_speed_trend.png")

    # 2. latency
    fig, ax = plt.subplots(figsize=(7.5, 3.2))
    ax.plot(x, nq.avg_latency_ms, "o-", color="#2c7a6b", lw=1.8, ms=4)
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels)
    ax.set_ylabel("ms")
    ax.set_title("Average latency", loc="left")
    for i in (0, len(nq) - 1):
        ax.annotate(f"{nq.avg_latency_ms.iloc[i]:.1f}", (i, nq.avg_latency_ms.iloc[i]),
                    xytext=(0, 7), textcoords="offset points", ha="center", fontsize=8,
                    color="#2c7a6b")
    save(fig, "02_national_latency_trend.png")

    # 3. coverage and sample depth, two panels
    per_tile = nq.tests / nq.tiles
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(8.5, 3.4))
    a1.bar(list(x), nq.tiles, color=THIN, width=0.6)
    a1.set_xticks(list(x))
    a1.set_xticklabels(labels, rotation=45, ha="right")
    a1.set_ylabel("tiles")
    a1.set_title("Tiles per quarter", loc="left")
    a2.plot(x, per_tile, "o-", color="#b8860b", lw=1.8, ms=4)
    a2.set_xticks(list(x))
    a2.set_xticklabels(labels, rotation=45, ha="right")
    a2.set_ylabel("tests per tile")
    a2.set_ylim(0, None)
    a2.set_title("Tests per tile", loc="left")
    save(fig, "03_coverage_and_sample_depth.png")

    # 4. city ranking, latest quarter
    cl = cl.copy()
    cl["city_en"] = cl.city.map(CITY_EN)
    missing = cl[cl.city_en.isna()].city.tolist()
    if missing:
        raise SystemExit(f"no English label for: {missing}")
    cl = cl.sort_values("avg_down_mbps")
    colours = [BLUE if t >= 5000 else THIN for t in cl.tests]

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(8.5, 6.2), sharey=True)
    a1.barh(cl.city_en, cl.avg_down_mbps, color=colours, height=0.65)
    a1.set_xlabel("average download, Mbps")
    a1.set_title("Download", loc="left")
    for y, v in enumerate(cl.avg_down_mbps):
        a1.text(v + 1.5, y, f"{v:.1f}", va="center", fontsize=7, color=GREY)

    a2.barh(cl.city_en, cl.avg_latency_ms,
            color=[WARN if v > 50 else THIN for v in cl.avg_latency_ms], height=0.65)
    a2.set_xlabel("average latency, ms")
    a2.set_title("Latency", loc="left")
    for y, v in enumerate(cl.avg_latency_ms):
        a2.text(v + 1.5, y, f"{v:.0f}", va="center", fontsize=7, color=GREY)

    a1.grid(axis="y", visible=False)
    a2.grid(axis="y", visible=False)
    a1.tick_params(axis="y", labelsize=8)
    fig.suptitle("Every group, 2026 Q3", x=0.01, ha="left", fontsize=10.5)
    save(fig, "04_city_ranking_2026q3.png", THIN_NOTE)

    # 5. year on year change
    cl = cl.sort_values("down_change_yoy")
    fig, ax = plt.subplots(figsize=(7.5, 6))
    ax.barh(cl.city_en, cl.down_change_yoy,
            color=[BLUE if v >= 0 else WARN for v in cl.down_change_yoy], height=0.65)
    ax.axvline(0, color="#666666", lw=0.8)
    ax.set_xlabel("change in average download vs the same quarter a year earlier, Mbps")
    ax.set_title("Gain over the year to 2026 Q3", loc="left")
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", labelsize=8)
    for y, v in enumerate(cl.down_change_yoy):
        ax.text(v + (0.8 if v >= 0 else -0.8), y, f"{v:+.1f}", va="center",
                ha="left" if v >= 0 else "right", fontsize=7, color=GREY)
    save(fig, "05_city_yoy_change.png", THIN_NOTE)


if __name__ == "__main__":
    main()
