#!/usr/bin/env python3
"""
Render every chart used in the README from the gold parquet tables.

Run from the project root after `transform/gold_market.py`:

    python charts/make_charts.py

The gold tables store city names in Arabic (the source language). Charts map
them to English here so the figures read cleanly for an English-language repo;
the pipeline itself is left untouched.
"""
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "data" / "gold"
OUT = Path(__file__).resolve().parent

CITY_EN = {
    "القاهرة": "Cairo",
    "الجيزة": "Giza",
    "الإسكندرية": "Alexandria",
    "بورسعيد": "Port Said",
    "السويس": "Suez",
    "الإسماعيلية": "Ismailia",
    "دمياط": "Damietta",
    "المنصورة": "Mansoura",
    "طنطا": "Tanta",
    "الزقازيق": "Zagazig",
    "بنها": "Banha",
    "كفر الشيخ": "Kafr El Sheikh",
    "دمنهور": "Damanhour",
    "شبين الكوم": "Shibin El Kom",
    "الفيوم": "Fayoum",
    "بني سويف": "Beni Suef",
    "المنيا": "Minya",
    "أسيوط": "Asyut",
    "سوهاج": "Sohag",
    "قنا": "Qena",
    "الأقصر": "Luxor",
    "أسوان": "Aswan",
    "الغردقة": "Hurghada",
    "شرم الشيخ": "Sharm El Sheikh",
    "مرسى مطروح": "Marsa Matrouh",
    "العريش": "Arish",
    "مناطق أخرى": "Other areas",
}

BLUE = "#1F6FEB"
PALE_BLUE = "#A8C5F5"
AMBER = "#C97C0A"
GRAY = "#8B949E"
TEAL = "#0F766E"
RED = "#B42318"
INK = "#24292F"
MUTED = "#57606A"

SOURCE = "Source: Ookla Open Data (Speedtest Global Performance), Egypt mobile tiles."
THIN_SAMPLE = 5000

plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.edgecolor": "#D0D7DE",
    "axes.labelcolor": INK,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "text.color": INK,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "legend.frameon": False,
})


def load(name):
    return duckdb.sql(f"SELECT * FROM read_parquet('{GOLD / (name + '.parquet')}')").df()


def quarters(df):
    return [f"{y} Q{q}" for y, q in zip(df.year, df.quarter)]


def titles(ax, title, sub, pad=26):
    ax.set_title(title, loc="left", pad=pad)
    ax.text(0, 1.014, sub, transform=ax.transAxes, fontsize=9.2, color=MUTED, va="bottom")


def fig_titles(fig, title, sub):
    """Figure-level title block, spaced in points so it holds at any figure height."""
    height_pt = fig.get_figheight() * 72
    fig.text(0.012, 0.995, title, fontsize=12, fontweight="bold", va="top", ha="left")
    fig.text(0.012, 0.995 - 19 / height_pt, sub, fontsize=9.2, color=MUTED,
             ha="left", va="top")
    return 48


def footnote(fig, text=SOURCE):
    fig.text(0.012, 0.012, text, fontsize=7.5, color=GRAY, ha="left", va="bottom")


def finish(fig, path, reserve_top=0, reserve_bottom=26):
    height_pt = fig.get_figheight() * 72
    fig.tight_layout(rect=(0, reserve_bottom / height_pt, 1, 1 - reserve_top / height_pt))
    footnote(fig)
    fig.savefig(OUT / path, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"wrote charts/{path}")


def chart_national_speed(nq):
    fig, ax = plt.subplots(figsize=(9, 4.6))
    x = list(range(len(nq)))

    ax.plot(x, nq.avg_down_mbps, marker="o", ms=5, lw=2.4, color=BLUE,
            label="Average download")
    ax.plot(x, nq.median_down_mbps, marker="o", ms=4, lw=2.0, color=AMBER, ls="--",
            label="Median download")
    ax.plot(x, nq.avg_up_mbps, marker="o", ms=4, lw=1.8, color=GRAY,
            label="Average upload")

    ax.set_xticks(x)
    ax.set_xticklabels(quarters(nq))
    ax.set_xlim(-0.35, len(nq) - 0.5)
    ax.set_ylim(0, 70)
    ax.set_ylabel("Mbps")
    ax.grid(axis="y", color="#EAEEF2", lw=0.9)
    ax.set_axisbelow(True)
    titles(ax, "Egypt mobile speeds, national average by quarter",
           "Average download 37.4 to 58.6 Mbps over eight quarters (+57%); "
           "median 23.6 to 39.9 Mbps (+69%)")

    for series, color in ((nq.avg_down_mbps, BLUE), (nq.median_down_mbps, AMBER),
                          (nq.avg_up_mbps, GRAY)):
        ax.annotate(f"{series.iloc[-1]:.1f}", (len(nq) - 1, series.iloc[-1]),
                    textcoords="offset points", xytext=(9, -3), color=color,
                    fontsize=9, fontweight="bold", va="center")

    ax.legend(loc="upper left", bbox_to_anchor=(0, 0.995), ncol=3, fontsize=8.5,
              handlelength=2.2, columnspacing=1.6)
    finish(fig, "01_national_speed_trend.png")


def chart_latency(nq):
    fig, ax = plt.subplots(figsize=(9, 3.5))
    x = list(range(len(nq)))
    ax.plot(x, nq.avg_latency_ms, marker="o", ms=5, lw=2.4, color=TEAL)
    ax.set_xticks(x)
    ax.set_xticklabels(quarters(nq))
    ax.set_xlim(-0.35, len(nq) - 0.5)
    ax.set_ylim(30, 46)
    ax.set_ylabel("ms")
    ax.grid(axis="y", color="#EAEEF2", lw=0.9)
    ax.set_axisbelow(True)
    titles(ax, "Average latency, national",
           "Peaked at 42.4 ms in 2025 Q1, ended at 37.4 ms: 3.0 ms below the starting quarter")
    for i, dy in ((0, 10), (len(nq) - 1, 10)):
        ax.annotate(f"{nq.avg_latency_ms.iloc[i]:.1f}", (i, nq.avg_latency_ms.iloc[i]),
                    textcoords="offset points", xytext=(0, dy), ha="center",
                    fontsize=9, fontweight="bold", color=TEAL)
    finish(fig, "02_national_latency_trend.png")


def chart_coverage(nq):
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.8))
    x = list(range(len(nq)))
    labels = quarters(nq)
    per_tile = nq.tests / nq.tiles

    ax = axes[0]
    ax.bar(x, nq.tiles, color=PALE_BLUE, width=0.62)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=45, ha="right")
    ax.set_ylabel("tiles")
    ax.set_ylim(0, 33000)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v / 1000:.0f}k" if v else "0"))
    ax.grid(axis="y", color="#EAEEF2", lw=0.9)
    ax.set_axisbelow(True)
    ax.set_title("Tiles covered per quarter", loc="left", pad=10)
    for i, v in enumerate(nq.tiles):
        ax.text(i, v + 500, f"{v / 1000:.1f}k", ha="center", fontsize=7.4, color=MUTED)

    ax = axes[1]
    ax.plot(x, per_tile, marker="o", ms=5, lw=2.4, color=AMBER)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=45, ha="right")
    ax.set_ylabel("tests per tile")
    ax.set_ylim(0, 14)
    ax.grid(axis="y", color="#EAEEF2", lw=0.9)
    ax.set_axisbelow(True)
    ax.set_title("Sample depth per tile", loc="left", pad=10)
    for i, ha, dx in ((0, "left", 3), (len(nq) - 1, "right", -3)):
        ax.annotate(f"{per_tile.iloc[i]:.1f}", (i, per_tile.iloc[i]),
                    textcoords="offset points", xytext=(dx, 10), ha=ha,
                    fontsize=9, fontweight="bold", color=AMBER)

    top = fig_titles(fig, "Coverage held steady while tests per tile fell 45%",
                     "Tile counts stayed between 23k and 29k; speedtests per tile fell 11.7 to 6.5")
    finish(fig, "03_coverage_and_sample_depth.png", reserve_top=top)


def chart_city_ranking(cl):
    cl = cl.copy()
    cl["city_en"] = cl.city.map(CITY_EN)
    if cl.city_en.isna().any():
        raise SystemExit(f"city name(s) missing from CITY_EN: {cl[cl.city_en.isna()].city.tolist()}")

    cl = cl.sort_values("avg_down_mbps")
    thin = (cl.tests < THIN_SAMPLE).tolist()
    down_colors = [PALE_BLUE if t else BLUE for t in thin]

    fig, axes = plt.subplots(1, 2, figsize=(9.6, 6.6), sharey=True)

    ax = axes[0]
    ax.barh(cl.city_en, cl.avg_down_mbps, color=down_colors, height=0.68)
    ax.set_xlabel("average download, Mbps")
    ax.set_xlim(0, 132)
    ax.grid(axis="x", color="#EAEEF2", lw=0.9)
    ax.set_axisbelow(True)
    ax.set_title("Download speed", loc="left", pad=10)
    for y, v in enumerate(cl.avg_down_mbps):
        ax.text(v + 2, y, f"{v:.1f}", va="center", fontsize=7.5, color=MUTED)

    ax = axes[1]
    lat_colors = [AMBER if v > 50 else "#9FB6D4" for v in cl.avg_latency_ms]
    ax.barh(cl.city_en, cl.avg_latency_ms, color=lat_colors, height=0.68)
    ax.set_xlabel("average latency, ms")
    ax.set_xlim(0, 96)
    ax.grid(axis="x", color="#EAEEF2", lw=0.9)
    ax.set_axisbelow(True)
    ax.set_title("Latency", loc="left", pad=10)
    for y, v in enumerate(cl.avg_latency_ms):
        ax.text(v + 1.5, y, f"{v:.0f}", va="center", fontsize=7.5, color=MUTED)

    axes[0].tick_params(axis="y", labelsize=8.4)
    top = fig_titles(fig, "Every city and the residual tile group, 2026 Q3",
                     "Pale bars mark groups under 5,000 speedtests, where one quarter is noisy. "
                     "Amber marks latency above 50 ms.")
    finish(fig, "04_city_ranking_2026q3.png", reserve_top=top)


def chart_city_yoy(cl):
    cl = cl.copy()
    cl["city_en"] = cl.city.map(CITY_EN)
    cl = cl.sort_values("down_change_yoy")
    colors = [TEAL if v >= 0 else RED for v in cl.down_change_yoy]

    fig, ax = plt.subplots(figsize=(8.4, 6.4))
    ax.barh(cl.city_en, cl.down_change_yoy, color=colors, height=0.68)
    ax.axvline(0, color="#C6CDD5", lw=1)
    ax.set_xlabel("change in average download vs the same quarter a year earlier, Mbps")
    ax.set_xlim(0, 63)
    ax.grid(axis="x", color="#EAEEF2", lw=0.9)
    ax.set_axisbelow(True)
    ax.tick_params(axis="y", labelsize=8.4)
    titles(ax, "Download speed gain over the year to 2026 Q3",
           "Every group improved; the largest gains sit outside the big cities")
    for y, v in enumerate(cl.down_change_yoy):
        ax.text(v + 1.2, y, f"+{v:.1f}", va="center", fontsize=7.5, color=MUTED)
    finish(fig, "05_city_yoy_change.png")


def main():
    nq = load("national_quarter").sort_values(["year", "quarter"]).reset_index(drop=True)
    cl = load("city_latest")
    chart_national_speed(nq)
    chart_latency(nq)
    chart_coverage(nq)
    chart_city_ranking(cl)
    chart_city_yoy(cl)


if __name__ == "__main__":
    main()
