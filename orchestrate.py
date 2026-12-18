"""Pure-Python orchestrator: runs the DAG in dependency order, logs every task
(status + duration) to the pipeline_log table, and stops at the first failure.

    python -m pipeline.orchestrate                 # normal run
    python -m pipeline.orchestrate --gdp-end-cap 2021
"""
import argparse
import datetime as dt

from . import config as cfg
from .db import init_schema, log_task, new_run_id
from .tasks import TASKS


def run_pipeline(gdp_end_cap=None, run_id=None, verbose=True):
    cfg.ensure_dirs()
    init_schema()
    run_id = run_id or new_run_id()
    done = set()
    for name, fn, deps in TASKS:
        assert set(deps) <= done, f"{name}: upstream not finished {set(deps) - done}"
        start, status, detail = dt.datetime.now(), "success", ""
        try:
            detail = fn(run_id=run_id, gdp_end_cap=gdp_end_cap)
        except Exception as exc:                      # log, then stop the run
            status, detail = "failed", repr(exc)
            raise
        finally:
            end = dt.datetime.now()
            log_task(run_id, name, start, end, status, detail)
            if verbose:
                print(f"[{run_id}] {name:17s} {status:8s} {(end - start).total_seconds():7.2f}s  {detail}")
        done.add(name)
    return run_id


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--gdp-end-cap", type=int, default=None,
                    help="only request GDP years up to this year (used to demo the incremental load)")
    run_pipeline(ap.parse_args().gdp_end_cap)
