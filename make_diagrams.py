"""Draws docs/architecture.png and docs/star_schema.png (run: python docs/make_diagrams.py)."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = Path(__file__).parent


def box(ax, x, y, w, h, text, fc, size=9, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=fc, ec="#33415c", lw=1.2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size,
            fontweight="bold" if bold else "normal", color="#1b263b")


def arrow(ax, x1, y1, x2, y2):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="-|>", color="#33415c", lw=1.4))


def architecture():
    fig, ax = plt.subplots(figsize=(11, 5.2)); ax.set_xlim(0, 11); ax.set_ylim(0, 5.2); ax.axis("off")
    ax.text(5.5, 4.95, "Pipeline architecture: sources -> ingestion -> data lake -> warehouse -> users",
            ha="center", fontsize=11, fontweight="bold")
    box(ax, .15, 3.2, 1.9, .9, "OWID energy\nCSV (full load)", "#e9ecef")
    box(ax, .15, 2.0, 1.9, .9, "World Bank GDP\nJSON API (incremental,\nyear watermark)", "#e9ecef", 8.5)
    box(ax, .15, .8, 1.9, .9, "World Bank countries\nJSON API (region,\nincome group)", "#e9ecef", 8.5)
    box(ax, 2.55, 1.6, 1.3, 1.9, "INGEST\nPython + retry\n\nHTTP -> raw files", "#ffd6a5", 9, True)
    for y in (3.65, 2.45, 1.25): arrow(ax, 2.05, y, 2.55, 2.55)
    # lake
    ax.add_patch(FancyBboxPatch((4.2, .55), 3.0, 3.55, boxstyle="round,pad=0.02,rounding_size=0.1",
                                fc="#f8f9fa", ec="#6c757d", lw=1.2, ls="--"))
    ax.text(5.7, 3.9, "DATA LAKE (Parquet / files)", ha="center", fontsize=9, fontweight="bold")
    box(ax, 4.4, 2.85, 2.6, .7, "BRONZE  raw CSV / JSON", "#cd7f32", 9, True)
    box(ax, 4.4, 1.85, 2.6, .7, "SILVER  typed + validated", "#c0c0c0", 9, True)
    box(ax, 4.4, .85, 2.6, .7, "GOLD  star-schema tables", "#ffd700", 9, True)
    arrow(ax, 3.85, 2.55, 4.4, 3.2)
    arrow(ax, 5.7, 2.85, 5.7, 2.55); arrow(ax, 5.7, 1.85, 5.7, 1.55)
    ax.text(7.3, 2.2, "CLEAN +\nQUALITY\n(6+5+5 rules)", fontsize=8, ha="left", color="#9d0208", fontweight="bold")
    box(ax, 7.3, .1, 1.5, .55, "QUARANTINE\nfailed rows", "#f4a6a6", 8)
    arrow(ax, 6.7, 1.85, 7.6, .65)
    # warehouse
    box(ax, 8.1, 1.6, 1.4, 1.9, "LOAD\nUPSERT\nPostgreSQL\nstar schema", "#bde0fe", 9, True)
    arrow(ax, 7.0, 1.2, 8.1, 2.1)
    box(ax, 9.75, 2.6, 1.1, .8, "SQL\nanalytics", "#caffbf", 9)
    box(ax, 9.75, 1.5, 1.1, .8, "Charts /\ntables", "#caffbf", 9)
    arrow(ax, 9.5, 2.7, 9.75, 3.0); arrow(ax, 9.5, 2.3, 9.75, 1.9)
    ax.add_patch(FancyBboxPatch((.05, .05), 7.0, .45, boxstyle="round,pad=0.01", fc="#fff3b0", ec="#8d6e00"))
    ax.text(3.55, .275, "ORCHESTRATION: Airflow DAG / Python runner - idempotent tasks, retries, run log, watermark",
            ha="center", va="center", fontsize=8.3)
    fig.savefig(OUT / "architecture.png", dpi=160, bbox_inches="tight"); plt.close(fig)


def star():
    fig, ax = plt.subplots(figsize=(9, 4.6)); ax.set_xlim(0, 9); ax.set_ylim(0, 4.6); ax.axis("off")
    ax.text(4.5, 4.35, "Star schema (grain: one row per country per year)", ha="center", fontsize=11, fontweight="bold")
    box(ax, 3.1, .6, 2.8, 3.1,
        "fact_energy\n\nPK/FK country_key\nPK/FK year_key\npopulation\ngdp\ngdp_per_capita (World Bank)\nprimary_energy_consumption\nenergy_per_capita\nrenewables_share_energy\nfossil_share_energy", "#bde0fe", 8.6, True)
    box(ax, .2, 1.6, 2.3, 1.5, "dim_country\n\nPK country_key\niso_code (unique)\ncountry_name\nregion\nincome_group", "#ffd6a5", 8.6, True)
    box(ax, 6.5, 1.9, 2.3, 1.0, "dim_year\n\nPK year_key\ndecade", "#ffd6a5", 8.6, True)
    arrow(ax, 3.1, 2.3, 2.5, 2.3); arrow(ax, 5.9, 2.4, 6.5, 2.4)
    fig.savefig(OUT / "star_schema.png", dpi=160, bbox_inches="tight"); plt.close(fig)


def dag():
    from pipeline.tasks import TASKS
    layers = {"ingest_energy": 0, "ingest_gdp": 0, "ingest_countries": 0, "clean_energy": 1, "clean_gdp": 1,
              "clean_countries": 1, "validate_data": 2, "create_gold": 3, "load_warehouse": 4, "run_analytics": 5}
    rows = {"ingest_energy": 2, "ingest_gdp": 1, "ingest_countries": 0, "clean_energy": 2, "clean_gdp": 1,
            "clean_countries": 0, "validate_data": 1, "create_gold": 1, "load_warehouse": 1, "run_analytics": 1}
    fig, ax = plt.subplots(figsize=(11, 3.3)); ax.set_xlim(-.2, 11.4); ax.set_ylim(-.4, 3.1); ax.axis("off")
    pos = {k: (layers[k] * 1.95, rows[k] * 1.0 + .2) for k in layers}
    for k, (x, y) in pos.items():
        box(ax, x, y, 1.65, .62, k, "#bde0fe" if "ingest" in k else "#ffd6a5" if "clean" in k else "#caffbf", 8)
    for name, _fn, deps in TASKS:
        for d in deps:
            arrow(ax, pos[d][0] + 1.65, pos[d][1] + .31, pos[name][0], pos[name][1] + .31)
    ax.text(5.7, 2.95, "Airflow DAG: energy_economy_pipeline", ha="center", fontsize=10, fontweight="bold")
    fig.savefig(OUT / "dag.png", dpi=160, bbox_inches="tight"); plt.close(fig)


if __name__ == "__main__":
    import sys; sys.path.insert(0, str(OUT.parent))
    architecture(); star(); dag(); print("diagrams written to", OUT)
