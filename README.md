# Energy & Economy - Data Engineering Course Project (Fall 2026)

Badr University in Assiut - School of AI & Data Management - Prof. Abdel-Rahman Hedar

**Team:** Mahmoud Yasser, Mostafa Mohamed, Mohamed Rajab

Automated pipeline: public data (OWID energy CSV + World Bank JSON APIs) -> Bronze/Silver/Gold data lake
(Parquet) -> data-quality checks with quarantine -> PostgreSQL star schema -> SQL answers, charts and a report.

```
Sources -> ingest -> BRONZE (raw) -> clean -> SILVER (typed, validated, Parquet) -> GOLD -> PostgreSQL star schema -> SQL / charts
                                      \-> QUARANTINE (rows that fail a rule)        (orchestrated as a DAG)
```

## Folder layout

```
pipeline/          ingest.py clean.py quality.py transform.py load.py analytics.py   <- the tasks
                   tasks.py (DAG definition)  orchestrate.py (runner + run log)  proof.py (evidence)
dags/              energy_economy_dag.py   Airflow DAG built from pipeline/tasks.py
sql/               schema.sql (star schema + ops tables)   analytics.sql (4 business questions)
tests/             test_quality_rules.py (pytest)   mock_worldbank.py (offline test API, SYNTHETIC numbers)
docs/              architecture.png, star_schema.png, dag.png, DATA_SOURCES.md, make_diagrams.py
report/            build_report.py   -> builds the PDF report from the real run results
data_sample/       small samples of the sources
scripts/           make_sample.py
notebooks/         run_in_colab.ipynb   one-click runner for Google Colab
data/  outputs/    created at run time (git-ignored): lake zones, charts, proof CSVs, PDF report
```

## Business questions (see `sql/analytics.sql`)

1. Does energy use per person rise with GDP per person? (yearly correlation)
2. Which countries have the highest renewable share of primary energy?
3. How did energy consumption of the 10 largest consumers change since 1990?
4. How does the renewable share differ by World Bank income group?

## Star schema (grain: one row per country per year)

`fact_energy(country_key, year_key, population, gdp, gdp_per_capita, primary_energy_consumption, energy_per_capita,
renewables_share_energy, fossil_share_energy)` with `dim_country(iso_code, country_name, region, income_group)` and
`dim_year(year_key, decade)`.

## How to run

**Option A - Google Colab (easiest):** open `notebooks/run_in_colab.ipynb`, upload the project zip when asked, run all cells.

**Option B - local machine**

```bash
docker compose up -d                                   # PostgreSQL 16 (or use your own server)
pip install -r requirements.txt
export DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/energy_dw

pytest -q tests                                        # unit tests of the quality rules
python -m pipeline.orchestrate                         # one pipeline run (run it twice: same result)
python -m pipeline.proof                               # full evidence: row counts, quarantine, incremental, idempotency, run log
python report/build_report.py                          # -> outputs/Energy_Economy_Report.pdf
python scripts/make_sample.py                          # refresh data_sample/
```

Results appear in `outputs/proof/*.csv` (evidence), `outputs/analytics/` (tables + charts) and the
`pipeline_log`, `quality_results`, `quarantine`, `stage_counts` tables in PostgreSQL.

**Airflow (optional):** `pip install apache-airflow`, put this repo on `PYTHONPATH`, set `DATABASE_URL`, copy
`dags/energy_economy_dag.py` to `$AIRFLOW_HOME/dags/`. The DAG uses the same task list as `python -m pipeline.orchestrate`.

## Requirement checklist

| Requirement | Where |
|---|---|
| 2+ sources, 2 formats, raw copy in bronze | `ingest.py` (CSV + JSON API), `data/bronze/` |
| Clean: types, duplicates, missing values, codes -> Parquet | `clean.py`, `data/silver/` |
| >= 5 quality rules + quarantine + counts | `quality.py` (16 rules), tables `quarantine`, `quality_results` |
| Star schema, 1 fact (clear grain), >= 2 dimensions | `sql/schema.sql` |
| DAG, idempotent, incremental load with watermark | `tasks.py`, `orchestrate.py`, `dags/`, `etl_watermark` table |
| Serve: SQL + charts | `sql/analytics.sql`, `analytics.py`, `outputs/analytics/` |
| Proof (counts, idempotency, incremental, run log) | `proof.py` -> `outputs/proof/` |
| Report | `report/build_report.py` |

## Data sources and licences

OWID energy data and the World Bank indicators are CC BY 4.0 - details in `docs/DATA_SOURCES.md`.
No personal data is processed.

## Testing without internet access to the World Bank

`tests/mock_worldbank.py` serves **synthetic** data with the same JSON shape as the World Bank API:
`python tests/mock_worldbank.py &` then `WB_BASE_URL=http://localhost:8765/v2 python -m pipeline.proof`.
Never use numbers from a mock run in the report.
