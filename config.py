"""Central configuration. Everything can be overridden with environment variables."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv("DATA_DIR", ROOT / "data"))
OUT_DIR = Path(os.getenv("OUT_DIR", ROOT / "outputs"))

DB_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/energy_dw",
)

OWID_URL = os.getenv(
    "OWID_URL",
    "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv",
)
WB_BASE = os.getenv("WB_BASE_URL", "https://api.worldbank.org/v2").rstrip("/")
GDP_INDICATOR = "NY.GDP.PCAP.CD"
GDP_FIRST_YEAR = int(os.getenv("GDP_FIRST_YEAR", "2000"))
WB_PER_PAGE = int(os.getenv("WB_PER_PAGE", "20000"))

# Data-lake zones
BRONZE = DATA_DIR / "bronze"      # raw, exactly as downloaded
SILVER = DATA_DIR / "silver"      # typed, cleaned, validated (Parquet)
STAGING = SILVER / "_typed"       # typed but not yet validated
GOLD = DATA_DIR / "gold"          # business-ready tables (Parquet)
QUARANTINE = DATA_DIR / "quarantine"

SCHEMA_SQL = ROOT / "sql" / "schema.sql"
ANALYTICS_SQL = ROOT / "sql" / "analytics.sql"


def ensure_dirs() -> None:
    for p in [BRONZE / "energy", BRONZE / "gdp", BRONZE / "countries",
              STAGING, SILVER, GOLD, QUARANTINE, OUT_DIR]:
        p.mkdir(parents=True, exist_ok=True)
