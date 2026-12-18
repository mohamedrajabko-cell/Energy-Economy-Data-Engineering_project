"""CLEAN: Bronze -> typed/deduplicated staging files in the Silver zone.
Tasks talk to each other only through files, so they can run as separate Airflow tasks."""
import json

import pandas as pd

from . import config as cfg
from .db import record_count

ENERGY_COLS = ["country", "iso_code", "year", "population", "gdp", "primary_energy_consumption",
               "energy_per_capita", "renewables_share_energy", "fossil_share_energy"]
ENERGY_NUM = ENERGY_COLS[3:]


def _std_code(s: pd.Series) -> pd.Series:
    return s.astype("string").str.strip().str.upper()


def clean_energy(run_id, **_):
    latest = (cfg.BRONZE / "energy" / "LATEST").read_text(encoding="utf-8").strip()
    df = pd.read_csv(cfg.BRONZE / "energy" / latest, usecols=ENERGY_COLS)
    df["country"] = df["country"].astype("string").str.strip()
    df["iso_code"] = _std_code(df["iso_code"])
    df["year"] = pd.to_numeric(df["year"], errors="coerce")
    for col in ENERGY_NUM:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df.to_parquet(cfg.STAGING / "energy.parquet", index=False)
    record_count(run_id, "typed", "owid_energy", len(df))
    return f"typed_rows={len(df)}"


def clean_gdp(run_id, **_):
    """Union all Bronze GDP files (oldest first) and keep the newest value per (country, year).
    NULL GDP values are kept as NULL (counted, not silently dropped)."""
    files = []
    for p in (cfg.BRONZE / "gdp").glob("wb_gdp_*.json"):
        payload = json.loads(p.read_text(encoding="utf-8"))
        files.append((payload.get("fetched_at", ""), payload.get("records") or []))
    files.sort(key=lambda t: t[0])

    frames = []
    for _, recs in files:
        if recs:
            frames.append(pd.DataFrame({
                "iso_code": [r.get("countryiso3code") for r in recs],
                "country": [(r.get("country") or {}).get("value") for r in recs],
                "year": [r.get("date") for r in recs],
                "gdp_per_capita": [r.get("value") for r in recs],
            }))
    df = (pd.concat(frames, ignore_index=True) if frames else
          pd.DataFrame(columns=["iso_code", "country", "year", "gdp_per_capita"]))
    df["iso_code"] = _std_code(df["iso_code"])
    df["country"] = df["country"].astype("string").str.strip()
    df["year"] = pd.to_numeric(df["year"], errors="coerce")
    df["gdp_per_capita"] = pd.to_numeric(df["gdp_per_capita"], errors="coerce")

    valid = df["iso_code"].fillna("").str.fullmatch(r"[A-Z]{3}")
    overlap = valid & df.duplicated(["iso_code", "year"], keep="last")   # older copy of same key
    df = df.loc[~overlap].copy()
    df.to_parquet(cfg.STAGING / "gdp.parquet", index=False)
    record_count(run_id, "typed", "worldbank_gdp", len(df))
    return (f"typed_rows={len(df)}; overlap_removed={int(overlap.sum())}; "
            f"null_gdp={int(df['gdp_per_capita'].isna().sum())}")


def clean_countries(run_id, **_):
    p = cfg.BRONZE / "countries" / "wb_countries.json"
    recs = json.loads(p.read_text(encoding="utf-8")).get("records") or []
    df = pd.DataFrame({
        "iso_code": [r.get("id") for r in recs],
        "country": [r.get("name") for r in recs],
        "region": [(r.get("region") or {}).get("value") for r in recs],
        "income_group": [(r.get("incomeLevel") or {}).get("value") for r in recs],
    })
    df["iso_code"] = _std_code(df["iso_code"])
    for col in ["country", "region", "income_group"]:
        df[col] = df[col].astype("string").str.strip()       # WB pads some names with spaces
    df.to_parquet(cfg.STAGING / "countries.parquet", index=False)
    record_count(run_id, "typed", "worldbank_countries", len(df))
    return f"typed_rows={len(df)}"
