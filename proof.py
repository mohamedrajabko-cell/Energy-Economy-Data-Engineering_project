"""PROOF that the pipeline works (assignment Section 5). Produces CSV/JSON evidence in outputs/proof/.

    python -m pipeline.proof            # reset DB, run: initial (GDP<=2021) -> incremental -> re-run -> re-load x2
"""
import json

import pandas as pd
from sqlalchemy import text

from . import config as cfg
from .db import get_engine, get_watermark, init_schema, reset_state
from .load import load_warehouse
from .orchestrate import run_pipeline

PROOF = cfg.OUT_DIR / "proof"


def q(sql, **p):
    with get_engine().connect() as c:
        return c.execute(text(sql), p).scalar_one()


def snapshot(label, run_id):
    gdp_ingest = pd.read_sql(text("""SELECT detail FROM pipeline_log
                 WHERE run_id=:r AND task='ingest_gdp'"""), get_engine(), params={"r": run_id})["detail"].iloc[0]
    bronze_gdp = q("SELECT COALESCE(SUM(row_count),0) FROM stage_counts WHERE run_id=:r AND stage='bronze' AND source='worldbank_gdp'", r=run_id)
    return {
        "label": label, "run_id": run_id,
        "gdp_request": gdp_ingest,
        "gdp_api_records_ingested": int(bronze_gdp),
        "fact_rows": int(q("SELECT COUNT(*) FROM fact_energy")),
        "fact_with_gdp": int(q("SELECT COUNT(*) FROM fact_energy WHERE gdp_per_capita IS NOT NULL")),
        "dim_country": int(q("SELECT COUNT(*) FROM dim_country")),
        "dim_year": int(q("SELECT COUNT(*) FROM dim_year")),
        "watermark": get_watermark("worldbank_gdp"),
    }


def checksum():
    return q("SELECT md5(string_agg(f::text, '|' ORDER BY country_key, year_key)) FROM fact_energy f")


def demo():
    PROOF.mkdir(parents=True, exist_ok=True)
    init_schema(); reset_state()
    snaps = []
    r1 = run_pipeline(gdp_end_cap=2021); snaps.append(snapshot("run1_initial_load (GDP years <= 2021)", r1))
    r2 = run_pipeline();                 snaps.append(snapshot("run2_incremental (years after watermark)", r2))
    r3 = run_pipeline();                 snaps.append(snapshot("run3_rerun_same_inputs", r3))

    n0, h0 = q("SELECT COUNT(*) FROM fact_energy"), checksum()
    load_warehouse(run_id="idem_check_1"); load_warehouse(run_id="idem_check_2")   # separate ids: keep run3 counts clean
    n1, h1 = q("SELECT COUNT(*) FROM fact_energy"), checksum()
    dup = q("SELECT COUNT(*) - COUNT(DISTINCT (country_key, year_key)) FROM fact_energy")

    idem = pd.DataFrame([{
        "rows_before": n0, "rows_after_2_extra_loads": n1, "checksum_before": h0, "checksum_after": h1,
        "duplicate_grain_rows": int(dup),
        "run2_vs_run3_fact_rows_equal": snaps[1]["fact_rows"] == snaps[2]["fact_rows"],
        "idempotent": bool(n0 == n1 and h0 == h1 and dup == 0 and snaps[1]["fact_rows"] == snaps[2]["fact_rows"]),
    }])
    inc = pd.DataFrame(snaps)
    inc["new_gdp_rows_in_warehouse"] = inc["fact_with_gdp"].diff().fillna(inc["fact_with_gdp"]).astype(int)

    stages = pd.read_sql(text("SELECT run_id, stage, source, row_count FROM stage_counts"), get_engine())
    last = stages[stages["run_id"] == r3]
    stage_tbl = (last.pivot_table(index="source", columns="stage", values="row_count", aggfunc="sum")
                 .reindex(columns=["source", "bronze", "typed", "silver", "quarantine", "gold", "warehouse"])
                 .dropna(axis=1, how="all"))
    stage_tbl.index.name = "dataset"
    stage_tbl.columns.name = None
    # GDP is loaded incrementally: its Bronze zone holds the files of ALL runs, so show the cumulative figure.
    g = stages[(stages["source"] == "worldbank_gdp") & stages["run_id"].isin([r1, r2, r3])]
    for st in ("source", "bronze"):
        stage_tbl.loc["worldbank_gdp", st] = g.loc[g["stage"] == st, "row_count"].sum()
    stage_tbl = stage_tbl.astype("Int64")
    quality = pd.read_sql(text("SELECT source, rule, passed, failed FROM quality_results WHERE run_id=:r ORDER BY source, rule"),
                          get_engine(), params={"r": r3})
    quar = pd.read_sql(text("SELECT source, rule, COUNT(*) AS quarantined_rows FROM quarantine WHERE run_id=:r GROUP BY 1,2 ORDER BY 1,2"),
                       get_engine(), params={"r": r3})
    log = pd.read_sql(text("""SELECT run_id, task, status, ROUND(duration_s::numeric,2) AS duration_s, detail
                              FROM pipeline_log ORDER BY start_time"""), get_engine())
    gaps = pd.read_sql(text("""SELECT COUNT(*) AS total_rows,
                 COUNT(*) FILTER (WHERE primary_energy_consumption IS NULL) AS missing_energy,
                 COUNT(*) FILTER (WHERE gdp_per_capita IS NULL) AS missing_gdp,
                 COUNT(*) FILTER (WHERE primary_energy_consumption IS NOT NULL AND gdp_per_capita IS NOT NULL) AS complete_rows
                 FROM fact_energy"""), get_engine())

    stage_tbl.to_csv(PROOF / "row_counts_by_stage.csv"); quality.to_csv(PROOF / "quality_rules.csv", index=False)
    quar.to_csv(PROOF / "quarantine_by_rule.csv", index=False); idem.to_csv(PROOF / "idempotency.csv", index=False)
    inc.to_csv(PROOF / "incremental.csv", index=False); log.to_csv(PROOF / "run_log.csv", index=False)
    gaps.to_csv(PROOF / "fact_completeness.csv", index=False)
    summary = {"final_run_id": r3, "idempotent": bool(idem["idempotent"].iloc[0]),
               "incremental_ok": bool(inc["new_gdp_rows_in_warehouse"].iloc[2] == 0 and inc["new_gdp_rows_in_warehouse"].iloc[1] > 0),
               "all_tasks_success": bool((log["status"] == "success").all())}
    (PROOF / "proof_summary.json").write_text(json.dumps(summary, indent=2))

    print("\n=== ROW COUNTS BY STAGE ===\n", stage_tbl.to_string())
    print("\n=== QUARANTINE BY RULE ===\n", quar.to_string(index=False))
    print("\n=== INCREMENTAL ===\n", inc.drop(columns=["run_id"]).to_string(index=False))
    print("\n=== IDEMPOTENCY ===\n", idem.T.to_string())
    print("\n=== SUMMARY ===", summary)
    return summary


if __name__ == "__main__":
    demo()
