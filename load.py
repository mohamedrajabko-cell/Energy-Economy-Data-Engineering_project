"""LOAD: Gold Parquet -> PostgreSQL star schema using UPSERTs on the natural keys.
Running the load N times gives the same warehouse (idempotent)."""
import pandas as pd
from sqlalchemy import text

from . import config as cfg
from .db import get_engine, get_watermark, record_count, init_schema

MEASURES = ["population", "gdp", "gdp_per_capita", "primary_energy_consumption",
            "energy_per_capita", "renewables_share_energy", "fossil_share_energy"]


def load_warehouse(run_id, **_):
    init_schema()
    fact = pd.read_parquet(cfg.GOLD / "fact_energy.parquet")
    dim_c = pd.read_parquet(cfg.GOLD / "dim_country.parquet")
    dim_y = pd.read_parquet(cfg.GOLD / "dim_year.parquet")
    gdp = pd.read_parquet(cfg.SILVER / "gdp.parquet")

    set_clause = ", ".join(f"{m} = EXCLUDED.{m}" for m in MEASURES)
    cols = ", ".join(MEASURES)
    sel = ", ".join(f"s.{m}" for m in MEASURES)

    with get_engine().begin() as c:                       # one transaction: all or nothing
        dim_c.to_sql("stg_country", c, if_exists="replace", index=False, method="multi", chunksize=2000)
        dim_y.to_sql("stg_year", c, if_exists="replace", index=False)
        fact.to_sql("stg_fact", c, if_exists="replace", index=False, method="multi", chunksize=5000)

        c.execute(text("""
            INSERT INTO dim_country (iso_code, country_name, region, income_group)
            SELECT iso_code, country_name, region, income_group FROM stg_country
            ON CONFLICT (iso_code) DO UPDATE SET
              country_name = EXCLUDED.country_name, region = EXCLUDED.region,
              income_group = EXCLUDED.income_group"""))
        c.execute(text("""
            INSERT INTO dim_year (year_key, decade)
            SELECT year_key, decade FROM stg_year ON CONFLICT (year_key) DO NOTHING"""))
        c.execute(text(f"""
            INSERT INTO fact_energy (country_key, year_key, {cols})
            SELECT d.country_key, s.year, {sel}
            FROM stg_fact s JOIN dim_country d ON d.iso_code = s.iso_code
            ON CONFLICT (country_key, year_key) DO UPDATE SET {set_clause}"""))
        for t in ("stg_country", "stg_year", "stg_fact"):
            c.execute(text(f"DROP TABLE {t}"))

        # Watermark advances only inside the same transaction as a successful load:
        # = newest year that really has a GDP value.
        years = gdp.loc[gdp["gdp_per_capita"].notna(), "year"]
        wm = int(years.max()) if not years.empty else get_watermark("worldbank_gdp")
        if wm is not None:
            c.execute(text("""
                INSERT INTO etl_watermark (source, last_year, updated_at) VALUES ('worldbank_gdp', :y, now())
                ON CONFLICT (source) DO UPDATE SET
                  last_year = GREATEST(etl_watermark.last_year, EXCLUDED.last_year), updated_at = now()"""),
                      {"y": wm})
        counts = {t: c.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar_one()
                  for t in ("fact_energy", "dim_country", "dim_year")}
    for t, n in counts.items():
        record_count(run_id, "warehouse", t, n)
    return f"fact={counts['fact_energy']} dim_country={counts['dim_country']} dim_year={counts['dim_year']} watermark={wm}"
