"""INGEST: download raw data into the Bronze zone (bytes/JSON kept exactly as received)."""
import datetime as dt
import hashlib
import json
import time
from pathlib import Path

import pandas as pd
import requests

from . import config as cfg
from .db import get_watermark, record_count


def http_get(url: str, tries: int = 4) -> requests.Response:
    """GET with timeout and bounded retries (linear back-off)."""
    for i in range(1, tries + 1):
        try:
            r = requests.get(url, timeout=90, headers={"User-Agent": "de-course-project/1.0"})
            r.raise_for_status()
            return r
        except requests.RequestException:
            if i == tries:
                raise
            time.sleep(2 * i)


def _now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def ingest_energy(run_id, **_):
    """OWID energy CSV = full snapshot (full load). The file name is its content hash,
    so re-running with unchanged source data does not create a second copy (idempotent)."""
    cfg.ensure_dirs()
    r = http_get(cfg.OWID_URL)
    digest = hashlib.sha256(r.content).hexdigest()[:12]
    path = cfg.BRONZE / "energy" / f"owid_energy_{digest}.csv"
    if not path.exists():
        path.write_bytes(r.content)
    (cfg.BRONZE / "energy" / "LATEST").write_text(path.name, encoding="utf-8")

    from io import BytesIO
    source_rows = len(pd.read_csv(BytesIO(r.content), usecols=["year"]))
    bronze_rows = len(pd.read_csv(path, usecols=["year"]))
    record_count(run_id, "source", "owid_energy", source_rows)
    record_count(run_id, "bronze", "owid_energy", bronze_rows)
    return f"file={path.name}; rows={bronze_rows}"


def _fetch_wb(url: str):
    """Fetch every page of a World Bank API call -> (metadata, records)."""
    first = http_get(url).json()
    if not (isinstance(first, list) and len(first) == 2 and first[0]):
        raise RuntimeError(f"Unexpected World Bank response: {str(first)[:300]}")
    meta, records = first[0], list(first[1] or [])
    for page in range(2, int(meta.get("pages", 1)) + 1):
        body = http_get(f"{url}&page={page}").json()
        if isinstance(body, list) and len(body) == 2:
            records.extend(body[1] or [])
    return meta, records


def ingest_gdp(run_id, gdp_end_cap=None, **_):
    """World Bank GDP per capita (JSON API) - INCREMENTAL LOAD with a year watermark.
    Only years after the stored watermark are requested."""
    cfg.ensure_dirs()
    wm = get_watermark("worldbank_gdp")
    start = cfg.GDP_FIRST_YEAR if wm is None else wm + 1
    this_year = dt.date.today().year
    end = min(gdp_end_cap, this_year) if gdp_end_cap else this_year
    if start > end:
        record_count(run_id, "source", "worldbank_gdp", 0)
        record_count(run_id, "bronze", "worldbank_gdp", 0)
        return f"nothing to request; watermark={wm}"

    url = (f"{cfg.WB_BASE}/country/all/indicator/{cfg.GDP_INDICATOR}"
           f"?format=json&date={start}:{end}&per_page={cfg.WB_PER_PAGE}")
    meta, records = _fetch_wb(url)
    payload = {"fetched_at": _now_iso(), "start": start, "end": end,
               "meta": meta, "records": records}
    # same year range -> same file name -> re-running overwrites instead of duplicating
    path = cfg.BRONZE / "gdp" / f"wb_gdp_{start}_{end}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    record_count(run_id, "source", "worldbank_gdp", int(meta.get("total", len(records))))
    record_count(run_id, "bronze", "worldbank_gdp", len(records))
    return f"watermark={wm}; requested={start}-{end}; records={len(records)}"


def ingest_countries(run_id, **_):
    """World Bank country list (region + income group) - small full snapshot (JSON)."""
    cfg.ensure_dirs()
    url = f"{cfg.WB_BASE}/country?format=json&per_page=400"
    meta, records = _fetch_wb(url)
    path = cfg.BRONZE / "countries" / "wb_countries.json"
    path.write_text(json.dumps({"fetched_at": _now_iso(), "meta": meta, "records": records},
                               ensure_ascii=False), encoding="utf-8")
    record_count(run_id, "source", "worldbank_countries", int(meta.get("total", len(records))))
    record_count(run_id, "bronze", "worldbank_countries", len(records))
    return f"records={len(records)}"
