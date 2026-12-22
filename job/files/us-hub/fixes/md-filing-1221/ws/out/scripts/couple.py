"""Print the issue's couple without and with the filing rule, and the level table by year."""
import numpy as np

from policyengine_us import CountryTaxBenefitSystem, Simulation

NAMES = [
    "md_gross_income", "md_minimum_filing_level", "md_must_file", "md_taxable_income",
    "md_income_tax_before_credits", "md_non_refundable_eitc", "md_poverty_line_credit", "eitc",
    "md_refundable_eitc", "md_ctc", "md_income_tax", "md_local_income_tax_before_credits", "md_local_eitc",
    "md_local_income_tax_before_refundable_credits", "md_montgomery_eitc", "income_tax", "household_tax",
]


def couple(forced, county):
    y = "2025"
    m = ["head", "spouse", "child"]
    unit = {"members": m, **({"md_must_file": {y: True}} if forced else {})}
    sim = Simulation(situation={
        "people": {"head": {"age": {y: 40}, "employment_income": {y: 25_000}}, "spouse": {"age": {y: 40}}, "child": {"age": {y: 10}}},
        "tax_units": {"t": unit}, "spm_units": {"s": {"members": m}}, "families": {"f": {"members": m}},
        "marital_units": {"m": {"members": m[:2]}, "c": {"members": m[2:]}},
        "households": {"h": {"members": m, "state_code": {y: "MD"}, "county": {y: county}}},
    })
    return {n: float(sim.calculate(n, 2025)[0]) for n in NAMES}


for county in ["MONTGOMERY_COUNTY_MD", "BALTIMORE_CITY_MD"]:
    before, after = couple(True, county), couple(False, county)
    print(county)
    for n in NAMES:
        print(f"   {n}: {before[n]:.2f} -> {after[n]:.2f}")

system = CountryTaxBenefitSystem()
print("year single joint separate hoh ss | aged single, joint one, joint both, separate, hoh, ss | separate + age amount")
for year in range(2019, 2027):
    p = system.parameters(f"{year}-01-01").gov.irs.deductions.standard
    a, x = p.amount, p.aged_or_blind.amount
    print(year, *(int(a[s]) for s in ["SINGLE", "JOINT", "SEPARATE", "HEAD_OF_HOUSEHOLD", "SURVIVING_SPOUSE"]), "|",
          int(a["SINGLE"] + x["SINGLE"]), int(a["JOINT"] + x["JOINT"]), int(a["JOINT"] + 2 * x["JOINT"]), int(a["SEPARATE"]),
          int(a["HEAD_OF_HOUSEHOLD"] + x["HEAD_OF_HOUSEHOLD"]), int(a["SURVIVING_SPOUSE"] + x["SURVIVING_SPOUSE"]), "|", int(a["SEPARATE"] + x["SEPARATE"]))
