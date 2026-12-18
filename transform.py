"""GOLD: join the validated Silver tables into star-schema-shaped, business-ready Parquet."""
import pandas as pd

from . import config as cfg
from .db import record_count


def create_gold(run_id, **_):
    e = pd.read_parquet(cfg.SILVER / "energy.parquet")
    g = pd.read_parquet(cfg.SILVER / "gdp.parquet")
    c = pd.read_parquet(cfg.SILVER / "countries.parquet")

    fact = e.drop(columns=["country"]).merge(
        g[["iso_code", "year", "gdp_per_capita"]], on=["iso_code", "year"],
        how="left", validate="one_to_one")                      # grain check: country x year

    names = (e.sort_values(["iso_code", "year"]).drop_duplicates("iso_code", keep="last")
              [["iso_code", "country"]].rename(columns={"country": "country_name"}))
    dim_country = names.merge(c[["iso_code", "region", "income_group"]], on="iso_code", how="left")
    dim_year = (pd.DataFrame({"year_key": sorted(fact["year"].unique())})
                .assign(decade=lambda d: (d["year_key"] // 10) * 10))

    fact.to_parquet(cfg.GOLD / "fact_energy.parquet", index=False)
    dim_country.to_parquet(cfg.GOLD / "dim_country.parquet", index=False)
    dim_year.to_parquet(cfg.GOLD / "dim_year.parquet", index=False)
    record_count(run_id, "gold", "fact_energy", len(fact))
    record_count(run_id, "gold", "dim_country", len(dim_country))
    record_count(run_id, "gold", "dim_year", len(dim_year))
    return (f"fact={len(fact)} (with_gdp={int(fact['gdp_per_capita'].notna().sum())}); "
            f"dim_country={len(dim_country)}; dim_year={len(dim_year)}")
