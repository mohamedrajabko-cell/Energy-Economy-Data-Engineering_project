"""SERVE: run the business-question SQL, save tables (CSV) and charts (PNG)."""
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from . import config as cfg
from .db import get_engine


def load_queries() -> dict:
    text_ = cfg.ANALYTICS_SQL.read_text(encoding="utf-8")
    out = {}
    for m in re.finditer(r"-- name: (\w+) \| (.*?)\n(.*?)(?=\n-- name:|\Z)", text_, re.S):
        out[m.group(1)] = (m.group(2).strip(), m.group(3).strip().rstrip(";"))
    return out


def run_analytics(run_id=None, **_):
    d = cfg.OUT_DIR / "analytics"
    d.mkdir(parents=True, exist_ok=True)
    res = {}
    for qid, (title, sql) in load_queries().items():
        df = pd.read_sql(sql, get_engine())
        df.to_csv(d / f"{qid}.csv", index=False)
        res[qid] = (title, df)

    def save(fig, name):
        fig.tight_layout(); fig.savefig(d / name, dpi=130); plt.close(fig)

    t, df = res["Q1"]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.plot(df["year"], df["correlation"], marker="o", color="#1f6f8b")
    ax.set(title="Q1: correlation of GDP per capita and energy per capita", xlabel="Year", ylabel="Pearson r")
    ax.grid(alpha=.3); save(fig, "Q1.png")

    t, df = res["Q2"]
    fig, ax = plt.subplots(figsize=(7, 3.8))
    ax.barh(df["country_name"][::-1], df["renewable_share_pct"][::-1], color="#2a9d8f")
    yr = int(df["year"].iloc[0]) if len(df) else ""
    ax.set(title=f"Q2: renewable share of primary energy, top 10 ({yr})", xlabel="% of primary energy")
    save(fig, "Q2.png")

    t, df = res["Q3"]
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    df.set_index("country_name")[["twh_1990", "twh_2000", "twh_2010", "twh_2020"]].plot.bar(ax=ax, width=.8)
    ax.set(title="Q3: primary energy consumption of the 10 largest consumers", xlabel="", ylabel="TWh")
    ax.legend(["1990", "2000", "2010", "2020"], ncol=4, fontsize=8); plt.setp(ax.get_xticklabels(), rotation=35, ha="right")
    save(fig, "Q3.png")

    t, df = res["Q4"]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    df.set_index("income_group")[["median_pct_2000", "median_pct_2010", "median_pct_2020"]].plot.bar(ax=ax, width=.8)
    ax.set(title="Q4: median renewable share by income group", xlabel="", ylabel="% of primary energy")
    ax.legend(["2000", "2010", "2020"]); plt.setp(ax.get_xticklabels(), rotation=15, ha="right")
    save(fig, "Q4.png")

    for qid, (title, df) in res.items():
        print(f"\n--- {qid}: {title} ---\n{df.to_string(index=False)}")
    return f"{len(res)} queries -> {d}"
