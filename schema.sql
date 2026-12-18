-- Star schema (PostgreSQL). Grain of fact_energy: ONE ROW PER COUNTRY PER YEAR.

CREATE TABLE IF NOT EXISTS dim_country (
    country_key  SERIAL PRIMARY KEY,
    iso_code     CHAR(3) UNIQUE NOT NULL,      -- natural key (ISO 3166-1 alpha-3)
    country_name TEXT NOT NULL,
    region       TEXT,                         -- World Bank region
    income_group TEXT                          -- World Bank income level
);

CREATE TABLE IF NOT EXISTS dim_year (
    year_key INT PRIMARY KEY,
    decade   INT NOT NULL
);

CREATE TABLE IF NOT EXISTS fact_energy (
    country_key                INT NOT NULL REFERENCES dim_country(country_key),
    year_key                   INT NOT NULL REFERENCES dim_year(year_key),
    population                 DOUBLE PRECISION,
    gdp                        DOUBLE PRECISION,
    gdp_per_capita             DOUBLE PRECISION,   -- World Bank, current US$
    primary_energy_consumption DOUBLE PRECISION,   -- TWh
    energy_per_capita          DOUBLE PRECISION,   -- kWh per person
    renewables_share_energy    DOUBLE PRECISION,   -- percent of primary energy
    fossil_share_energy        DOUBLE PRECISION,   -- percent of primary energy
    PRIMARY KEY (country_key, year_key)
);
CREATE INDEX IF NOT EXISTS ix_fact_energy_year ON fact_energy (year_key);

-- Operational tables ---------------------------------------------------------
CREATE TABLE IF NOT EXISTS quarantine (
    run_id TEXT, source TEXT, rule TEXT, iso_code TEXT,
    year DOUBLE PRECISION, record_json TEXT
);
CREATE TABLE IF NOT EXISTS quality_results (
    run_id TEXT, source TEXT, rule TEXT, passed INT, failed INT
);
CREATE TABLE IF NOT EXISTS etl_watermark (
    source TEXT PRIMARY KEY, last_year INT, updated_at TIMESTAMP
);
CREATE TABLE IF NOT EXISTS pipeline_log (
    run_id TEXT, task TEXT, start_time TIMESTAMP, end_time TIMESTAMP,
    duration_s DOUBLE PRECISION, status TEXT, detail TEXT
);
CREATE TABLE IF NOT EXISTS stage_counts (
    run_id TEXT, stage TEXT, source TEXT, row_count BIGINT, recorded_at TIMESTAMP
);

CREATE OR REPLACE VIEW vw_latest_quality AS
SELECT * FROM quality_results
WHERE run_id = (SELECT MAX(run_id) FROM quality_results);
