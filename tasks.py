"""The DAG definition, shared by the pure-Python runner and the Airflow DAG."""
from .analytics import run_analytics
from .clean import clean_countries, clean_energy, clean_gdp
from .ingest import ingest_countries, ingest_energy, ingest_gdp
from .load import load_warehouse
from .quality import validate_data
from .transform import create_gold

# (task_id, callable, upstream task ids)
TASKS = [
    ("ingest_energy",    ingest_energy,    []),
    ("ingest_gdp",       ingest_gdp,       []),
    ("ingest_countries", ingest_countries, []),
    ("clean_energy",     clean_energy,     ["ingest_energy"]),
    ("clean_gdp",        clean_gdp,        ["ingest_gdp"]),
    ("clean_countries",  clean_countries,  ["ingest_countries"]),
    ("validate_data",    validate_data,    ["clean_energy", "clean_gdp", "clean_countries"]),
    ("create_gold",      create_gold,      ["validate_data"]),
    ("load_warehouse",   load_warehouse,   ["create_gold"]),
    ("run_analytics",    run_analytics,    ["load_warehouse"]),
]
