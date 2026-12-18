"""OFFLINE TEST SERVER that imitates the *shape* of the two World Bank API endpoints used by the
pipeline (country list + GDP indicator, incl. pagination, aggregates, null values, WB-only codes).
The numbers it serves are SYNTHETIC - use it only to test the code, never for report results.

    python tests/mock_worldbank.py --port 8765 --iso-from data/bronze/energy
    WB_BASE_URL=http://localhost:8765/v2 python -m pipeline.orchestrate
"""
import argparse
import json
import zlib
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pandas as pd

REGIONS = ["East Asia & Pacific", "Europe & Central Asia", "Latin America & Caribbean",
           "Middle East & North Africa", "North America", "South Asia", "Sub-Saharan Africa"]
INCOMES = ["Low income", "Lower middle income", "Upper middle income", "High income"]
AGGREGATES = [("WLD", "World"), ("EUU", "European Union"), ("HIC", "High income")]
THIS_YEAR_NULL_FROM = 2025


def build(iso_codes):
    countries, names = [], {}
    for iso in iso_codes:
        h = zlib.crc32(iso.encode())
        countries.append({"id": iso, "iso2Code": iso[:2], "name": f"{iso} land",
                          "region": {"id": "X", "iso2code": "X", "value": REGIONS[h % 7] + " "},   # WB pads with a space
                          "incomeLevel": {"id": "Y", "iso2code": "Y", "value": INCOMES[h % 4]}})
        names[iso] = f"{iso} land"
    for iso, nm in AGGREGATES:
        countries.append({"id": iso, "name": nm, "region": {"id": "NA", "iso2code": "NA", "value": "Aggregates"},
                          "incomeLevel": {"id": "NA", "iso2code": "NA", "value": "Aggregates"}})
        names[iso] = nm
    countries.append({"id": "XKX", "name": "Kosovo", "region": {"id": "ECS", "iso2code": "Z7", "value": "Europe & Central Asia"},
                      "incomeLevel": {"id": "UMC", "iso2code": "XT", "value": "Upper middle income"}})
    names["XKX"] = "Kosovo"          # WB-only code: must be rejected by rule G5
    return countries, names


def gdp_records(names, start, end):
    out = []
    for iso, nm in names.items():
        h = zlib.crc32(iso.encode())
        for y in range(start, end + 1):
            val = None if (y >= THIS_YEAR_NULL_FROM or (h + y) % 17 == 0) else round(800 + (h % 40000) * (1 + 0.03 * (y - 2000)), 2)
            out.append({"indicator": {"id": "NY.GDP.PCAP.CD", "value": "GDP per capita (current US$)"},
                        "country": {"id": iso[:2], "value": nm}, "countryiso3code": iso,
                        "date": str(y), "value": val, "unit": "", "obs_status": "", "decimal": 0})
    return out


class Handler(BaseHTTPRequestHandler):
    COUNTRIES, NAMES = [], {}

    def log_message(self, *a):
        pass

    def _send(self, body):
        data = json.dumps(body).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

    def do_GET(self):
        u = urlparse(self.path); q = parse_qs(u.query)
        per_page = int(q.get("per_page", ["50"])[0]); page = int(q.get("page", ["1"])[0])
        if u.path.endswith("/country"):
            recs = self.COUNTRIES
        else:
            a, b = q["date"][0].split(":")
            recs = gdp_records(self.NAMES, int(a), int(b))
        pages = max(1, -(-len(recs) // per_page))
        meta = {"page": page, "pages": pages, "per_page": per_page, "total": len(recs)}
        self._send([meta, recs[(page - 1) * per_page: page * per_page]])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--iso-from", default="data/bronze/energy")
    a = ap.parse_args()
    d = Path(a.iso_from)
    csv = d / (d / "LATEST").read_text().strip()
    iso = sorted(pd.read_csv(csv, usecols=["iso_code"])["iso_code"].dropna().str.upper().unique())
    iso = [i for i in iso if len(i) == 3]
    Handler.COUNTRIES, Handler.NAMES = build(iso)
    print(f"mock World Bank API on :{a.port} ({len(iso)} countries)")
    HTTPServer(("127.0.0.1", a.port), Handler).serve_forever()
