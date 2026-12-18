"""Create small sample files for the repository from the REAL Bronze data (run after a pipeline run).
    python scripts/make_sample.py"""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import config as cfg  # noqa: E402

OUT = cfg.ROOT / "data_sample"; OUT.mkdir(exist_ok=True)
KEEP_ISO = ["EGY", "USA", "DEU", "CHN", "BRA", "NOR"]

latest = (cfg.BRONZE / "energy" / "LATEST").read_text().strip()
e = pd.read_csv(cfg.BRONZE / "energy" / latest)
e[e["iso_code"].isin(KEEP_ISO) & (e["year"] >= 2015)].to_csv(OUT / "owid_energy_sample.csv", index=False)
e[e["iso_code"].isna()].head(10).to_csv(OUT / "owid_energy_aggregates_sample.csv", index=False)   # rows that rule E1 quarantines

for f in sorted((cfg.BRONZE / "gdp").glob("wb_gdp_*.json"))[:1]:
    d = json.loads(f.read_text()); d["records"] = [r for r in d["records"] if r.get("countryiso3code") in KEEP_ISO][:60]
    (OUT / "worldbank_gdp_sample.json").write_text(json.dumps(d, indent=1))
c = cfg.BRONZE / "countries" / "wb_countries.json"
if c.exists():
    d = json.loads(c.read_text()); d["records"] = [r for r in d["records"] if r.get("id") in KEEP_ISO + ["WLD"]]
    (OUT / "worldbank_countries_sample.json").write_text(json.dumps(d, indent=1))
print("samples written to", OUT)
