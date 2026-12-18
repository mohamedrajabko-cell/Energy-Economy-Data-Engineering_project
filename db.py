"""Database helpers: engine, schema creation, run log, stage counts, watermark."""
import datetime as dt
from functools import lru_cache

from sqlalchemy import create_engine, text

from . import config as cfg


@lru_cache(maxsize=1)
def get_engine():
    return create_engine(cfg.DB_URL, pool_pre_ping=True)


def init_schema() -> None:
    """Idempotent: every statement is CREATE ... IF NOT EXISTS / OR REPLACE."""
    sql = cfg.SCHEMA_SQL.read_text(encoding="utf-8")
    with get_engine().begin() as c:
        c.exec_driver_sql(sql)


def reset_state() -> None:
    """Empty ONLY this project's tables AND its data-lake zones (used by the demo/proof run).
    Bronze/energy is kept: it is content-addressed, so re-using it cannot change results."""
    import shutil
    for zone in (cfg.BRONZE / "gdp", cfg.BRONZE / "countries", cfg.SILVER, cfg.GOLD, cfg.QUARANTINE):
        shutil.rmtree(zone, ignore_errors=True)
    cfg.ensure_dirs()
    with get_engine().begin() as c:
        c.execute(text("""
            TRUNCATE TABLE pipeline_log, quality_results, quarantine, stage_counts,
                           fact_energy, dim_year, dim_country, etl_watermark
            RESTART IDENTITY CASCADE"""))


def log_task(run_id, task, start, end, status, detail) -> None:
    with get_engine().begin() as c:
        c.execute(text("""
            INSERT INTO pipeline_log (run_id, task, start_time, end_time, duration_s, status, detail)
            VALUES (:r,:t,:s,:e,:d,:st,:de)"""),
                  {"r": run_id, "t": task, "s": start, "e": end,
                   "d": (end - start).total_seconds(), "st": status, "de": str(detail)[:1000]})


def record_count(run_id, stage, source, n) -> None:
    """Row count of `source` at `stage` (source/bronze/typed/silver/quarantine/gold/warehouse)."""
    with get_engine().begin() as c:
        c.execute(text("""
            INSERT INTO stage_counts (run_id, stage, source, row_count, recorded_at)
            VALUES (:r,:st,:so,:n, now())"""),
                  {"r": run_id, "st": stage, "so": source, "n": int(n)})


def get_watermark(source: str):
    with get_engine().connect() as c:
        row = c.execute(text("SELECT last_year FROM etl_watermark WHERE source=:s"),
                        {"s": source}).fetchone()
    return int(row[0]) if row else None


def new_run_id() -> str:
    return dt.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
