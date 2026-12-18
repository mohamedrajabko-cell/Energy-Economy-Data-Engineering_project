"""Airflow DAG - the SAME tasks/edges as pipeline.tasks.TASKS, so the pure-Python runner and
Airflow always agree.  Put the repo on PYTHONPATH (or install it) and copy/symlink this file to
$AIRFLOW_HOME/dags/.  Set DATABASE_URL (and optionally DATA_DIR) in the Airflow environment.

Idempotency: every task is safe to retry (content-addressed/overwriting Bronze files,
UPSERT load).  Incremental: ingest_gdp reads/writes the year watermark in PostgreSQL."""
import datetime as dt

from airflow import DAG
from airflow.operators.python import PythonOperator

from pipeline.tasks import TASKS

default_args = {"owner": "de-team", "retries": 2, "retry_delay": dt.timedelta(minutes=2)}

with DAG(
    dag_id="energy_economy_pipeline",
    description="OWID energy (CSV) + World Bank GDP/countries (JSON) -> PostgreSQL star schema",
    start_date=dt.datetime(2026, 1, 1),
    schedule="@weekly",
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["data-engineering", "course-project"],
) as dag:
    ops = {}
    for task_id, fn, _deps in TASKS:
        def _call(fn=fn, ts_nodash=None, **_):
            from pipeline.db import init_schema
            init_schema()
            return fn(run_id=ts_nodash)           # ts_nodash = sortable run id, e.g. 20261217T200000

        ops[task_id] = PythonOperator(task_id=task_id, python_callable=_call)

    for task_id, _fn, deps in TASKS:
        for d in deps:
            ops[d] >> ops[task_id]
