"""Unit tests for the data-quality rules (no database or network needed).   Run: pytest -q"""
import pandas as pd

from pipeline.quality import apply_rules, country_rules, energy_rules, gdp_rules


def energy_df():
    return pd.DataFrame({
        "country": list("ABCDEFG"),
        "iso_code": pd.array(["EGY", "EGY", "USA", None, "usa1", "FRA", "DEU"], dtype="string"),
        "year": [2000, 2000, 1700, 2001, 2001, 2002, 2003],
        "population": [1.0, 1.0, 1.0, 1.0, 1.0, -5.0, 1.0],
        "primary_energy_consumption": [10.0, 10.0, 5.0, 5.0, 5.0, 5.0, -1.0],
        "renewables_share_energy": [10.0, 10.0, 5.0, 5.0, 5.0, 5.0, 140.0],
    })


def failed(rules):
    return {name: int(mask.fillna(False).sum()) for name, mask in rules}


def test_energy_rules_flag_each_defect():
    f = failed(energy_rules(energy_df(), ymax=2026))
    assert f["E1_iso3_valid"] == 2            # None and 'usa1'
    assert f["E2_year_valid"] == 1            # 1700
    assert f["E3_country_year_unique"] == 1   # second EGY/2000
    assert f["E4_energy_non_negative"] == 1
    assert f["E5_renewable_share_0_100"] == 1
    assert f["E6_population_non_negative"] == 1


def test_apply_rules_removes_failing_rows_and_counts():
    df = energy_df()
    df["iso_code"] = df["iso_code"].str.upper()
    good, q, stats = apply_rules(df, energy_rules(df, 2026), "owid_energy")
    assert len(good) == 1                                   # only the first EGY/2000 row passes everything
    assert (q["source"] == "owid_energy").all() and len(q) >= 1
    assert all(p + f == len(df) for _, _, p, f in stats)   # passed + failed = input for every rule


def test_gdp_reference_rule():
    g = pd.DataFrame({"iso_code": pd.array(["EGY", "WLD", "XKX"], dtype="string"),
                      "year": [2020, 2020, 2020], "gdp_per_capita": [1.0, 2.0, None]})
    f = failed(gdp_rules(g, valid_energy_iso={"EGY"}, ymax=2026))
    assert f["G5_iso_exists_in_energy"] == 2 and f["G4_gdp_non_negative"] == 0


def test_country_rules_aggregates():
    c = pd.DataFrame({"iso_code": pd.array(["EGY", "WLD"], dtype="string"),
                      "region": pd.array(["Middle East & North Africa", "Aggregates"], dtype="string"),
                      "income_group": pd.array(["Lower middle income", "Aggregates"], dtype="string")})
    assert failed(country_rules(c))["C4_not_an_aggregate"] == 1
