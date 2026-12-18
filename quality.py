"""QUALITY: >= 5 rules per source. Failing rows go to the quarantine table/Parquet and are
counted per rule. Rows that pass every rule are written to Silver."""
import datetime as dt

import pandas as pd

from . import config as cfg
from .db import get_engine, record_count

Q_COLS = ["source", "rule", "iso_code", "year", "record_json"]


def iso_ok(s: pd.Series) -> pd.Series:
    return s.fillna("").str.fullmatch(r"[A-Z]{3}")


def energy_rules(e: pd.DataFrame, ymax: int):
    """Return [(rule_name, mask_of_FAILING_rows)]."""
    ok = iso_ok(e["iso_code"])
    return [
        ("E1_iso3_valid", ~ok),                                        # aggregates (World, Africa...) have no ISO-3
        ("E2_year_valid", e["year"].isna() | ~e["year"].between(1800, ymax)),
        ("E3_country_year_unique", ok & e.duplicated(["iso_code", "year"], keep="first")),
        ("E4_energy_non_negative", e["primary_energy_consumption"].notna() & (e["primary_energy_consumption"] < 0)),
        ("E5_renewable_share_0_100", e["renewables_share_energy"].notna() & ~e["renewables_share_energy"].between(0, 100)),
        ("E6_population_non_negative", e["population"].notna() & (e["population"] < 0)),
    ]


def gdp_rules(g: pd.DataFrame, valid_energy_iso: set, ymax: int):
    ok = iso_ok(g["iso_code"])
    return [
        ("G1_iso3_valid", ~ok),
        ("G2_year_valid", g["year"].isna() | ~g["year"].between(1960, ymax)),
        ("G3_country_year_unique", ok & g.duplicated(["iso_code", "year"], keep="first")),
        ("G4_gdp_non_negative", g["gdp_per_capita"].notna() & (g["gdp_per_capita"] < 0)),
        ("G5_iso_exists_in_energy", ok & ~g["iso_code"].isin(valid_energy_iso)),   # valid reference
    ]


def country_rules(c: pd.DataFrame):
    ok = iso_ok(c["iso_code"])
    return [
        ("C1_iso3_valid", ~ok),
        ("C2_iso_unique", ok & c.duplicated("iso_code", keep="first")),
        ("C3_region_present", c["region"].isna()),
        ("C4_not_an_aggregate", c["region"].fillna("").str.lower().eq("aggregates")),  # out of scope
        ("C5_income_group_present", c["income_group"].isna()),
    ]


def apply_rules(df, rules, source):
    """Count and quarantine each failed rule separately (a row may fail more than one)."""
    bad_any = pd.Series(False, index=df.index)
    parts, stats = [], []
    for name, mask in rules:
        mask = mask.fillna(False).astype(bool)
        failed = int(mask.sum())
        stats.append((source, name, int(len(df) - failed), failed))
        if failed:
            part = df.loc[mask].copy()
            part["record_json"] = part.apply(lambda r: r.to_json(), axis=1)
            parts.append(part.assign(source=source, rule=name).reindex(columns=Q_COLS))   # sources without a year -> NULL
        bad_any |= mask
    q = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=Q_COLS)
    return df.loc[~bad_any].copy(), q, stats


def validate_data(run_id, **_):
    ymax = dt.date.today().year
    e = pd.read_parquet(cfg.STAGING / "energy.parquet")
    g = pd.read_parquet(cfg.STAGING / "gdp.parquet")
    c = pd.read_parquet(cfg.STAGING / "countries.parquet")

    e_good, e_q, e_stats = apply_rules(e, energy_rules(e, ymax), "owid_energy")
    valid_iso = set(e_good["iso_code"].dropna())
    g_good, g_q, g_stats = apply_rules(g, gdp_rules(g, valid_iso, ymax), "worldbank_gdp")
    c_good, c_q, c_stats = apply_rules(c, country_rules(c), "worldbank_countries")

    e_good["year"] = e_good["year"].astype(int)
    g_good["year"] = g_good["year"].astype(int)
    e_good.to_parquet(cfg.SILVER / "energy.parquet", index=False)
    g_good.to_parquet(cfg.SILVER / "gdp.parquet", index=False)
    c_good.to_parquet(cfg.SILVER / "countries.parquet", index=False)

    q = pd.concat([e_q, g_q, c_q], ignore_index=True)
    q.to_parquet(cfg.QUARANTINE / "quarantine.parquet", index=False)
    stats = pd.DataFrame(e_stats + g_stats + c_stats, columns=["source", "rule", "passed", "failed"])

    with get_engine().begin() as conn:
        if not q.empty:
            q.assign(run_id=run_id, year=pd.to_numeric(q["year"], errors="coerce")) \
             .to_sql("quarantine", conn, if_exists="append", index=False)
        stats.assign(run_id=run_id).to_sql("quality_results", conn, if_exists="append", index=False)

    for src, before, good in [("owid_energy", e, e_good), ("worldbank_gdp", g, g_good),
                              ("worldbank_countries", c, c_good)]:
        record_count(run_id, "silver", src, len(good))
        record_count(run_id, "quarantine", src, len(before) - len(good))   # distinct rows removed
    return (f"silver(energy/gdp/countries)={len(e_good)}/{len(g_good)}/{len(c_good)}; "
            f"quarantine_records={len(q)}")
