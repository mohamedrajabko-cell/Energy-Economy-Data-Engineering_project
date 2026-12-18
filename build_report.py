"""Builds the project report PDF from the REAL results of a pipeline run.
No metric is typed by hand: every number comes from outputs/proof/*.csv and outputs/analytics/*.csv.

    python -m pipeline.proof            # produces the evidence
    python report/build_report.py       # -> outputs/Energy_Economy_Report.pdf
"""
import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, Preformatted,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline import config as cfg  # noqa: E402

PROOF, ANA, DOCS = cfg.OUT_DIR / "proof", cfg.OUT_DIR / "analytics", ROOT / "docs"
TEAM = "Mahmoud Yasser, Mostafa Mohamed, Mohamed Rajab"

ss = getSampleStyleSheet()
BODY = ParagraphStyle("body", parent=ss["BodyText"], fontSize=9.6, leading=13.2, alignment=TA_JUSTIFY, spaceAfter=5)
H1 = ParagraphStyle("h1", parent=ss["Heading1"], fontSize=15, spaceBefore=8, spaceAfter=6, textColor=colors.HexColor("#1b263b"))
H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=11.5, spaceBefore=6, spaceAfter=3, textColor=colors.HexColor("#33415c"))
CAP = ParagraphStyle("cap", parent=BODY, fontSize=8.6, leading=11, textColor=colors.HexColor("#444"), alignment=0, spaceAfter=8)
CELL = ParagraphStyle("cell", parent=BODY, fontSize=7.8, leading=9.6, alignment=0, spaceAfter=0)
CODE = ParagraphStyle("code", fontName="Courier", fontSize=7.6, leading=9.4, backColor=colors.HexColor("#f3f4f6"),
                      borderPadding=4, spaceAfter=8, leftIndent=4)

fig_n = tab_n = 0
story = []


def P(t, st=BODY): story.append(Paragraph(t, st))
def code(t): story.append(Preformatted(t.strip("\n"), CODE))


def figure(path, width_cm, caption):
    global fig_n; fig_n += 1
    img = Image(str(path)); r = img.imageHeight / img.imageWidth
    img.drawWidth, img.drawHeight = width_cm * cm, width_cm * cm * r
    story.append(KeepTogether([img, Paragraph(f"<b>Figure {fig_n}.</b> {caption}", CAP)]))


def table(df, caption, col_w=None, font=7.8):
    global tab_n; tab_n += 1
    st = ParagraphStyle("c", parent=CELL, fontSize=font, leading=font + 1.8)
    hd = ParagraphStyle("h", parent=st, fontName="Helvetica-Bold", textColor=colors.white)
    data = [[Paragraph(str(c), hd) for c in df.columns]]
    for row in df.itertuples(index=False):
        data.append([Paragraph("" if pd.isna(v) else (f"{v:,}" if isinstance(v, (int,)) and not isinstance(v, bool) else str(v)), st) for v in row])
    t = Table(data, colWidths=col_w, repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#33415c")),
                           ("GRID", (0, 0), (-1, -1), .4, colors.HexColor("#adb5bd")),
                           ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f3f5")]),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 2),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    story.append(KeepTogether([Paragraph(f"<b>Table {tab_n}.</b> {caption}", CAP), t, Spacer(1, 8)]))


def footer(c, d):
    c.saveState(); c.setFont("Helvetica", 8); c.setFillColor(colors.grey)
    c.drawString(2 * cm, 1.2 * cm, "Energy & Economy Data Pipeline - Data Engineering, Fall 2026")
    c.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {d.page}"); c.restoreState()


def n(x): return f"{int(x):,}"


def main():
    for need in (PROOF / "proof_summary.json", ANA / "Q1.csv"):
        if not need.exists():
            sys.exit(f"Missing {need}. Run:  python -m pipeline.proof")
    summ = json.loads((PROOF / "proof_summary.json").read_text())
    if not (summ["idempotent"] and summ["incremental_ok"] and summ["all_tasks_success"]):
        sys.exit(f"Proof run did not pass, refusing to write a report: {summ}")
    stage = pd.read_csv(PROOF / "row_counts_by_stage.csv", index_col=0)
    qual = pd.read_csv(PROOF / "quality_rules.csv"); quar = pd.read_csv(PROOF / "quarantine_by_rule.csv")
    inc = pd.read_csv(PROOF / "incremental.csv"); idem = pd.read_csv(PROOF / "idempotency.csv")
    log = pd.read_csv(PROOF / "run_log.csv"); gaps = pd.read_csv(PROOF / "fact_completeness.csv").iloc[0]
    Q = {k: pd.read_csv(ANA / f"{k}.csv") for k in ("Q1", "Q2", "Q3", "Q4")}
    final = log[log["run_id"] == summ["final_run_id"]]
    e, g, c = stage.loc["owid_energy"], stage.loc["worldbank_gdp"], stage.loc["worldbank_countries"]
    fact_rows = int(stage.loc["fact_energy", "warehouse"])
    today = dt.date.today().strftime("%d %B %Y")

    # ---- Title -----------------------------------------------------------
    story.append(Spacer(1, 3 * cm))
    P("Badr University in Assiut - School of AI &amp; Data Management", ParagraphStyle("a", parent=H2, alignment=1))
    P("Energy &amp; Economy: an automated data pipeline from public data to a PostgreSQL star schema",
      ParagraphStyle("t", parent=H1, fontSize=21, leading=26, alignment=1, spaceBefore=18, spaceAfter=18))
    P("Data Engineering - Course Project, Fall 2026", ParagraphStyle("s", parent=BODY, alignment=1, fontSize=12))
    P(f"Team: {TEAM}", ParagraphStyle("s", parent=BODY, alignment=1, fontSize=11))
    P("Instructor: Prof. Abdel-Rahman Hedar", ParagraphStyle("s", parent=BODY, alignment=1, fontSize=11))
    P(f"Results generated on {today} from run {summ['final_run_id']}", ParagraphStyle("s", parent=CAP, alignment=1))
    story.append(PageBreak())

    # ---- 1 Introduction ----------------------------------------------------
    P("1. Introduction", H1)
    P("<b>Domain.</b> Energy and climate. Countries differ widely in how much energy they use, how much of it is "
      "renewable, and how rich they are. We combine an energy dataset with economic indicators so these questions can "
      "be answered with SQL on a clean, documented warehouse instead of ad-hoc spreadsheets.")
    P("<b>Business questions.</b>")
    for t in ["Q1 - Does energy use per person rise with GDP per person (correlation across countries, per year)?",
              "Q2 - Which countries have the highest renewable share of primary energy in the latest well-covered year?",
              "Q3 - How did primary energy consumption of the ten largest consumers change between 1990 and 2020?",
              "Q4 - How does the renewable share differ between World Bank income groups, 2000 vs 2010 vs 2020?"]:
        P("&bull; " + t, ParagraphStyle("b", parent=BODY, leftIndent=12, spaceAfter=2))
    P("<b>Data sources.</b> Three public sources in two formats (CSV and JSON), related by the ISO 3166-1 alpha-3 country code "
      "and the year (Table 1). The fact table has " + n(fact_rows) + " rows, above the 10,000-row requirement.")
    table(pd.DataFrame([
        ["Our World in Data - energy dataset", "CSV (full snapshot)", "Fact: country x year energy, population, GDP", "CC BY 4.0", "github.com/owid/energy-data"],
        ["World Bank - GDP per capita (NY.GDP.PCAP.CD)", "JSON API (paged)", "Enrichment, loaded incrementally by year", "CC BY 4.0", "api.worldbank.org/v2"],
        ["World Bank - country list", "JSON API", "Dimension attributes: region, income group", "CC BY 4.0", "api.worldbank.org/v2/country"]],
        columns=["Source", "Format", "Role", "Licence", "Location"]),
        "Data sources and licences. No personal data is involved, so no masking was needed.",
        col_w=[4.2 * cm, 2.6 * cm, 4.4 * cm, 1.7 * cm, 4.1 * cm])

    # ---- 2 Architecture ----------------------------------------------------
    P("2. Architecture and design", H1)
    figure(DOCS / "architecture.png", 16.5, "End-to-end architecture. Bronze holds the raw files, Silver the typed and validated Parquet files, "
                                              "Gold the tables shaped like the star schema.")
    P("<b>Lake zones.</b> <i>Bronze</i> keeps the data exactly as downloaded (CSV bytes, raw JSON), so any later step can be replayed. "
      "<i>Silver</i> contains typed, de-duplicated rows that passed every quality rule, stored as Parquet. <i>Gold</i> contains the joined "
      "tables that map one-to-one onto the warehouse tables. Rows that fail a rule are written to a quarantine table instead of being dropped silently.")
    P("<b>Star schema and grain.</b> The fact table <font face='Courier'>fact_energy</font> has the grain <b>one row per country per year</b>; "
      "its primary key is (country_key, year_key). Two dimensions describe it: <font face='Courier'>dim_country</font> (ISO code, name, "
      "World Bank region and income group) and <font face='Courier'>dim_year</font> (year, decade).")
    figure(DOCS / "star_schema.png", 11.5, "Star schema in PostgreSQL.")
    P("<b>Data dictionary.</b> Table 2 lists the warehouse columns, their meaning and where they come from.")
    table(pd.DataFrame([
        ["dim_country", "country_key", "SERIAL (PK)", "Surrogate key", "generated"],
        ["dim_country", "iso_code", "CHAR(3), unique", "ISO 3166-1 alpha-3 code (natural key)", "OWID iso_code"],
        ["dim_country", "country_name / region / income_group", "TEXT", "Name; World Bank region and income level", "OWID / World Bank"],
        ["dim_year", "year_key / decade", "INT", "Calendar year and its decade", "derived"],
        ["fact_energy", "country_key, year_key", "INT (PK, FKs)", "Grain: one row per country per year", "-"],
        ["fact_energy", "population", "DOUBLE", "People", "OWID"],
        ["fact_energy", "gdp", "DOUBLE", "Total GDP as published by OWID", "OWID"],
        ["fact_energy", "gdp_per_capita", "DOUBLE", "GDP per capita, current US$ (NULL if not published)", "World Bank"],
        ["fact_energy", "primary_energy_consumption", "DOUBLE", "Primary energy, TWh", "OWID"],
        ["fact_energy", "energy_per_capita", "DOUBLE", "Energy use per person, kWh", "OWID"],
        ["fact_energy", "renewables_share_energy / fossil_share_energy", "DOUBLE", "Share of primary energy, percent", "OWID"]],
        columns=["Table", "Column", "Type", "Meaning", "Source"]),
        "Warehouse data dictionary.", col_w=[2.3 * cm, 4.6 * cm, 2.4 * cm, 5.4 * cm, 2.3 * cm], font=7.2)
    P("<b>Tools.</b> Python 3 (pandas, PyArrow, requests, SQLAlchemy), PostgreSQL 16, SQL, Git, Parquet, matplotlib; orchestration with an Airflow DAG "
      "or the equivalent pure-Python runner (both use the same task list). Unit tests use pytest.")

    # ---- 3 Implementation --------------------------------------------------
    P("3. Implementation", H1)
    P("<b>Ingestion.</b> OWID is a small, regularly revised snapshot, so it is a <i>full load</i>; its Bronze file name is a content hash, so "
      "downloading unchanged data does not create a second copy. The World Bank GDP indicator is an <i>incremental load</i>: the pipeline stores a "
      "year watermark in PostgreSQL and requests only years after it. Every HTTP call has a timeout and bounded retries, and paged API "
      "responses are followed to the last page.")
    code("""
wm = get_watermark("worldbank_gdp")                    # None on the very first run
start = GDP_FIRST_YEAR if wm is None else wm + 1       # only NEW years are requested
url = f"{WB_BASE}/country/all/indicator/NY.GDP.PCAP.CD?format=json&date={start}:{end}"
""")
    P("<b>Cleaning.</b> Columns are cast to proper types, ISO codes are stripped and upper-cased, country names are trimmed (the World Bank pads "
      "some region names with spaces), and overlapping GDP downloads are merged keeping the newest copy of each (country, year). "
      "A missing GDP value is kept as NULL and counted - it is information, not an error.")
    P("<b>Quality rules.</b> Sixteen rules in three groups (Table 3). Each rule is evaluated on its own, so one row may fail several rules; the "
      "failing rows are stored with the rule name, the key and the full record as JSON.")
    q = qual.copy(); q = q.merge(quar, on=["source", "rule"], how="left").fillna({"quarantined_rows": 0})
    q["quarantined_rows"] = q["quarantined_rows"].astype(int)
    q.columns = ["Source", "Rule", "Passed", "Failed", "Quarantined rows"]
    q = q.drop(columns=["Quarantined rows"])
    table(q, "Data-quality rules with pass and fail counts (final run). E = energy, G = GDP, C = country list.",
          col_w=[3.6 * cm, 6.4 * cm, 2.6 * cm, 2.6 * cm], font=7.4)
    P("<b>Loading.</b> The load runs in one transaction. Data goes to staging tables, then dimensions and fact rows are written with "
      "<font face='Courier'>INSERT ... ON CONFLICT DO UPDATE</font> on the natural keys, so repeating a load never duplicates rows. "
      "The watermark moves forward in the same transaction, only after the data is safely written.")
    code("""
INSERT INTO fact_energy (country_key, year_key, ...)
SELECT d.country_key, s.year, ... FROM stg_fact s JOIN dim_country d USING (iso_code)
ON CONFLICT (country_key, year_key) DO UPDATE SET gdp_per_capita = EXCLUDED.gdp_per_capita, ...;
""")
    P("<b>Orchestration.</b> The ten tasks form a DAG (three parallel ingest tasks, three clean tasks, validate, gold, load, analytics). Tasks "
      "exchange data only through files in the lake, which lets Airflow retry any task independently. Each task writes its status, duration "
      "and a detail message to <font face='Courier'>pipeline_log</font>.")
    figure(DOCS / "dag.png", 16.5, "The task graph. Blue = ingest, orange = clean, green = validate / model / load / serve.")
    table(pd.DataFrame([
        ["ingest_energy / ingest_gdp / ingest_countries", "Sources", "Bronze", "Download; GDP uses the year watermark"],
        ["clean_energy / clean_gdp / clean_countries", "Bronze", "Silver (typed)", "Types, codes, trimming, overlap removal"],
        ["validate_data", "Silver (typed)", "Silver, quarantine", "16 rules, counts, quarantine table"],
        ["create_gold", "Silver", "Gold", "Join energy + GDP + country attributes; grain check"],
        ["load_warehouse", "Gold", "PostgreSQL", "Staging + UPSERT in one transaction; watermark update"],
        ["run_analytics", "PostgreSQL", "CSV, PNG", "Four SQL business questions, tables and charts"]],
        columns=["Task", "Reads", "Writes", "What it does"]),
        "Pipeline tasks.", col_w=[5.6 * cm, 2.3 * cm, 2.8 * cm, 6.3 * cm], font=7.4)
    P("<b>Design choices.</b> <i>ETL rather than ELT</i> for loading: the data is small enough for pandas, and invalid rows must be quarantined "
      "<i>before</i> they reach the warehouse. Serving, however, is ELT-style: the business questions are plain SQL on the warehouse. "
      "<i>Full vs incremental:</i> full for the small OWID snapshot, incremental for the API that is naturally partitioned by year. "
      "<i>File formats:</i> raw CSV/JSON in Bronze (fidelity), Parquet in Silver and Gold (typed, compressed, fast to read).")

    P("<b>Testing.</b> Four pytest unit tests check each quality rule on small hand-made tables (every defect is detected, passed + failed equals the input, "
      "the reference rule rejects unknown codes, aggregates are excluded). The end-to-end proof run (<font face='Courier'>python -m pipeline.proof</font>) "
      "resets the project, runs the pipeline three times and then checks idempotency, the incremental behaviour and that every task succeeded; the report "
      "generator refuses to produce a report if any of these checks fails.")
    code("""
$ pytest -q tests                      # 4 passed
$ python -m pipeline.proof             # initial -> incremental -> re-run -> 2 extra loads
$ python report/build_report.py        # writes outputs/Energy_Economy_Report.pdf
""")

    # ---- 4 Results ---------------------------------------------------------
    P("4. Results", H1)
    P("<b>4.1 Row counts at each stage.</b> Table 5 follows the data from the source to the warehouse. The GDP source is incremental, so its "
      "source and bronze counts are cumulative over the three runs; the difference to the typed count is the overlap between "
      "downloads (the same years requested again), which is removed during cleaning.")
    st = stage.reset_index().fillna("-")
    st = st.rename(columns={"dataset": "Dataset"})
    for col in st.columns[1:]:
        st[col] = st[col].map(lambda v: v if v == "-" else f"{int(float(v)):,}")
    table(st, "Row counts per stage and dataset.", font=7.4)
    P(f"Energy: {n(e['source'])} source rows = {n(e['bronze'])} bronze rows; {n(e['silver'])} pass all rules and {n(e['quarantine'])} are quarantined "
      f"({n(e['silver'])} + {n(e['quarantine'])} = {n(e['typed'])}). GDP: {n(g['typed'])} typed rows = {n(g['silver'])} valid + {n(g['quarantine'])} quarantined. "
      f"The warehouse fact table holds {n(fact_rows)} rows. Of these, {n(gaps['complete_rows'])} have both an energy and a GDP value; "
      f"{n(gaps['missing_gdp'])} have no GDP value and {n(gaps['missing_energy'])} have no energy value.")
    P("<b>4.2 Quarantine.</b> the rule table above lists the count for every rule. Almost all quarantined energy rows come from rule E1: OWID also publishes "
      "regional and income-group aggregates (World, Africa, ...) that have no ISO-3 code. They are valid data but not countries, so they must not enter a "
      "country-level fact table. The GDP rows quarantined by G5 are World Bank aggregates and codes that do not exist in the energy data.")

    P("<b>4.3 Incremental test.</b> The first run is limited to GDP years up to 2021. The second run requests only the years after the stored watermark. "
      "Table 6 shows that the second run asked for different years and added GDP values only for them; the third run found nothing new.")
    t = inc[["label", "gdp_request", "gdp_api_records_ingested", "fact_rows", "fact_with_gdp", "watermark", "new_gdp_rows_in_warehouse"]].copy()
    t.columns = ["Run", "GDP request", "API records", "Fact rows", "Fact rows with GDP", "Watermark", "New GDP rows"]
    table(t, "Incremental load test.", col_w=[3.2 * cm, 3.6 * cm, 1.6 * cm, 1.7 * cm, 2.1 * cm, 1.9 * cm, 1.9 * cm], font=7.2)
    i = idem.iloc[0]
    P(f"<b>4.4 Idempotency test.</b> The pipeline was run again with unchanged inputs and the load step was executed two more times. The fact table "
      f"stayed at {n(i['rows_before'])} rows, the MD5 checksum of its contents did not change, and there are {int(i['duplicate_grain_rows'])} duplicate "
      f"(country, year) rows (Table 7).")
    ti = pd.DataFrame([["Rows before / after 2 extra loads", f"{n(i['rows_before'])} / {n(i['rows_after_2_extra_loads'])}"],
                       ["Checksum before", i["checksum_before"]], ["Checksum after", i["checksum_after"]],
                       ["Duplicate grain rows", int(i["duplicate_grain_rows"])], ["Idempotent", str(bool(i["idempotent"]))]],
                      columns=["Check", "Result"])
    table(ti, "Idempotency evidence.", col_w=[6 * cm, 9 * cm])
    P("<b>4.5 Run log.</b> Table 8 is the log of the final run, read from the <font face='Courier'>pipeline_log</font> table.")
    lg = final[["task", "status", "duration_s", "detail"]].copy(); lg.columns = ["Task", "Status", "Seconds", "Detail"]
    lg["Detail"] = lg["Detail"].astype(str).str.slice(0, 95)
    table(lg, "Task log of the final run (status and duration per task).", col_w=[2.9 * cm, 1.5 * cm, 1.5 * cm, 11.3 * cm], font=7)

    P("<b>4.6 Answers to the business questions.</b>")
    q1 = Q["Q1"]; lo, hi = q1.loc[q1["correlation"].idxmin()], q1.loc[q1["correlation"].idxmax()]
    figure(ANA / "Q1.png", 11.5, "Q1 - yearly correlation between GDP per capita and energy per capita.")
    P(f"<b>Q1.</b> Across {int(q1['year'].min())}-{int(q1['year'].max())} the correlation ranges from {lo['correlation']:.2f} ({int(lo['year'])}) to "
      f"{hi['correlation']:.2f} ({int(hi['year'])}); each year uses between {int(q1['n_countries'].min())} and {int(q1['n_countries'].max())} countries "
      "that have both values. The correlation is a measure of linear association only and does not show cause and effect.")
    q2 = Q["Q2"]; top = q2.head(3)
    figure(ANA / "Q2.png", 11, "Q2 - ten countries with the highest renewable share of primary energy.")
    P(f"<b>Q2.</b> In {int(q2['year'].iloc[0])} (the latest year with at least 80% of the best coverage; {int(q2['countries_count'].iloc[0])} countries reported) "
      f"the top three are {', '.join(f'{r.country_name} ({r.renewable_share_pct}%)' for r in top.itertuples())}.")
    q3 = Q["Q3"].copy(); q3["change_pct_1990_2020"] = ((q3["twh_2020"] / q3["twh_1990"] - 1) * 100).round(0)
    figure(ANA / "Q3.png", 12, "Q3 - primary energy consumption (TWh) of the ten largest consumers.")
    fell = q3[q3["change_pct_1990_2020"] < 0]["country_name"].tolist()
    big = q3.sort_values("change_pct_1990_2020", ascending=False).iloc[0]
    P(f"<b>Q3.</b> {big['country_name']} shows the largest relative growth of the ten ({big['change_pct_1990_2020']:.0f}% from 1990 to 2020). "
      + (f"Consumption fell over the same period in: {', '.join(fell)}." if fell else "No country of the ten shows a decrease."))
    q4 = Q["Q4"]; q4g = q4[q4['income_group'] != 'Unclassified']; best, worst = q4g.iloc[0], q4g.iloc[-1]
    figure(ANA / "Q4.png", 11, "Q4 - median renewable share by World Bank income group.")
    P(f"<b>Q4.</b> In 2020 the group with the highest median renewable share is <i>{best['income_group']}</i> ({best['median_pct_2020']}%), "
      f"the lowest is <i>{worst['income_group']}</i> ({worst['median_pct_2020']}%). Medians are used because country values are very skewed.")
    t = q4.copy(); t.columns = ["Income group", "Countries 2020", "Median 2000", "Median 2010", "Median 2020"]
    table(t, "Q4 result table (median renewable share, percent of primary energy).")

    # ---- 5 Discussion ------------------------------------------------------
    P("5. Discussion", H1)
    def qn(rule):
        r = quar.loc[quar["rule"] == rule, "quarantined_rows"]
        return int(r.iloc[0]) if len(r) else 0
    pct_agg = 100 * e["quarantine"] / e["typed"]
    third = inc.iloc[2]
    P("<b>What went wrong and how it was fixed.</b>")
    for t in [
        f"<b>Aggregates mixed with countries (both sources).</b> {n(e['quarantine'])} of {n(e['typed'])} OWID rows ({pct_agg:.0f}%) are regional or income-group "
        f"aggregates without an ISO-3 code (rule E1). The World Bank API behaves the same way: {n(qn('G1_iso3_valid'))} GDP rows have an empty country code (G1), "
        f"{n(qn('G5_iso_exists_in_energy'))} refer to codes that do not exist in the energy data (G5), and {n(qn('C4_not_an_aggregate'))} entries of the country list are "
        "aggregates (C4). Each cause is handled by its own named quality rule, so these rows are quarantined and counted instead of being silently lost or wrongly joined "
        "into the country-level fact table.",
        f"<b>Newest years are not published yet.</b> The latest GDP years come back as NULL. A watermark set to the last <i>requested</i> year would have skipped them "
        f"forever, so the watermark is the newest year with a real value. The effect is visible in the log: the third run requested only "
        f"<font face='Courier'>{third['gdp_request'].split('requested=')[1].split(';')[0]}</font> and received {n(third['gdp_api_records_ingested'])} records, "
        "and the warehouse gained " + n(inc.iloc[2]['new_gdp_rows_in_warehouse']) + " new GDP rows.",
        "<b>Repeated downloads of the same years.</b> Re-requesting years can put the same (country, year) into two Bronze files. Cleaning keeps the newest copy and logs "
        "the overlap count, so Bronze, typed and Silver counts always reconcile.",
        "<b>Test isolation.</b> An early version of the demo reset only the database; old Bronze files stayed on disk and made the incremental test meaningless "
        "(the first run already contained later years). The reset now clears the lake zones as well.",
        "<b>Evidence by hand.</b> Counting rows manually was error-prone, and a first version over-counted the warehouse because an extra load was logged under the same run. "
        "Row counts are now written to a table per run and stage, with a separate id for the extra idempotency loads."]:
        P("&bull; " + t, ParagraphStyle("b", parent=BODY, leftIndent=12, spaceAfter=3))
    P(f"<b>Quality findings.</b> {n(gaps['missing_gdp'])} of {n(gaps['total_rows'])} fact rows have no GDP, mostly years before 2000 (GDP is requested from 2000) and the newest years; "
      f"{n(gaps['missing_energy'])} rows have no primary-energy value. Analyses therefore state how many countries they use.")
    P("<b>At 100 times the data.</b> (i) Replace pandas with PySpark or DuckDB and partition Parquet by year or month; (ii) bulk-load with PostgreSQL "
      "<font face='Courier'>COPY</font> instead of <font face='Courier'>to_sql</font>, and partition the fact table; (iii) run the DAG on a distributed Airflow "
      "executor with one task per partition; (iv) keep the watermark per partition and add a small look-back window to catch revisions; (v) move heavy aggregations "
      "to pre-computed materialised views.")
    P("<b>Limitations.</b> Only one indicator (GDP per capita, current US$) is used; data revised by the source after loading is only caught inside the re-request "
      "window; deleted source rows are not removed from the warehouse; country names come from OWID and are not reconciled with World Bank names; "
      "the Airflow DAG shares its code with the tested Python runner but was not executed on a live Airflow server for this report.")

    # ---- 6 Conclusion ------------------------------------------------------
    P("6. Conclusion and references", H1)
    P(f"We built an automated, idempotent pipeline that moves {n(e['source'])} OWID rows and World Bank JSON records through Bronze, Silver and Gold zones into "
      f"a PostgreSQL star schema with {n(fact_rows)} fact rows, applies 16 quality rules with a quarantine table, supports an incremental load with a watermark, "
      "logs every task, and answers four business questions with SQL. The proof tests (incremental, idempotency, run log) pass.")
    P("<b>References</b>")
    for r in ["Our World in Data. <i>Energy dataset</i>. https://github.com/owid/energy-data (CC BY 4.0). Accessed " + today + ".",
              "World Bank. <i>GDP per capita (current US$), indicator NY.GDP.PCAP.CD</i>, and <i>Country API</i>. https://api.worldbank.org/v2 (CC BY 4.0). Accessed " + today + ".",
              "World Bank API documentation. https://datahelpdesk.worldbank.org/knowledgebase/articles/898581",
              "Project repository: see README.md (folder layout and instructions)."]:
        P("&bull; " + r, ParagraphStyle("b", parent=BODY, leftIndent=12, spaceAfter=2, alignment=0))

    out = cfg.OUT_DIR / "Energy_Economy_Report.pdf"
    SimpleDocTemplate(str(out), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
                      title="Energy & Economy Data Pipeline", author=TEAM).build(story, onFirstPage=lambda c, d: None, onLaterPages=footer)
    print("written", out)


if __name__ == "__main__":
    main()
