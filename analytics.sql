-- Business questions answered on the star schema (each query starts with a name marker line).

-- name: Q1 | Does energy use per person rise with GDP per person? (yearly correlation across countries)
SELECT year_key AS year, COUNT(*) AS n_countries,
       ROUND(corr(gdp_per_capita, energy_per_capita)::numeric, 3) AS correlation
FROM fact_energy
WHERE gdp_per_capita IS NOT NULL AND energy_per_capita IS NOT NULL AND year_key >= 2000
GROUP BY year_key HAVING COUNT(*) >= 30
ORDER BY year_key;

-- name: Q2 | Which countries have the highest renewable share of primary energy (latest well-covered year)?
WITH c AS (
    SELECT year_key, COUNT(*) AS n FROM fact_energy
    WHERE renewables_share_energy IS NOT NULL GROUP BY year_key
),
y AS (
    SELECT year_key AS yr, n AS countries_count FROM c
    WHERE n >= 0.8 * (SELECT MAX(n) FROM c)
    ORDER BY year_key DESC LIMIT 1
)
SELECT cn.country_name, f.year_key AS year, y.countries_count,
       ROUND(f.renewables_share_energy::numeric, 1) AS renewable_share_pct
FROM fact_energy f
JOIN dim_country cn USING (country_key)
CROSS JOIN y
WHERE f.year_key = y.yr AND f.renewables_share_energy IS NOT NULL
ORDER BY f.renewables_share_energy DESC
LIMIT 10;

-- name: Q3 | How did primary energy consumption (TWh) of the 10 biggest consumers change since 1990?
SELECT c.country_name,
  ROUND(MAX(CASE WHEN year_key = 1990 THEN primary_energy_consumption END)::numeric, 0) AS twh_1990,
  ROUND(MAX(CASE WHEN year_key = 2000 THEN primary_energy_consumption END)::numeric, 0) AS twh_2000,
  ROUND(MAX(CASE WHEN year_key = 2010 THEN primary_energy_consumption END)::numeric, 0) AS twh_2010,
  ROUND(MAX(CASE WHEN year_key = 2020 THEN primary_energy_consumption END)::numeric, 0) AS twh_2020
FROM fact_energy f JOIN dim_country c USING (country_key)
WHERE year_key IN (1990, 2000, 2010, 2020)
GROUP BY c.country_name
ORDER BY twh_2020 DESC NULLS LAST
LIMIT 10;

-- name: Q4 | How does the renewable share differ by World Bank income group? (median across countries)
SELECT COALESCE(c.income_group, 'Unclassified') AS income_group,
  COUNT(DISTINCT c.country_key) FILTER (WHERE f.year_key = 2020 AND f.renewables_share_energy IS NOT NULL) AS countries_2020,
  ROUND((percentile_cont(0.5) WITHIN GROUP (ORDER BY f.renewables_share_energy)
         FILTER (WHERE f.year_key = 2000))::numeric, 1) AS median_pct_2000,
  ROUND((percentile_cont(0.5) WITHIN GROUP (ORDER BY f.renewables_share_energy)
         FILTER (WHERE f.year_key = 2010))::numeric, 1) AS median_pct_2010,
  ROUND((percentile_cont(0.5) WITHIN GROUP (ORDER BY f.renewables_share_energy)
         FILTER (WHERE f.year_key = 2020))::numeric, 1) AS median_pct_2020
FROM fact_energy f JOIN dim_country c USING (country_key)
WHERE f.renewables_share_energy IS NOT NULL AND f.year_key IN (2000, 2010, 2020)
GROUP BY COALESCE(c.income_group, 'Unclassified')
ORDER BY median_pct_2020 DESC NULLS LAST;
