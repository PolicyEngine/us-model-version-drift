"""Compare Maryland results with and without the filing rule over many households.

`md_must_file` set to true for everyone reproduces the tax without the rule.
"""
import itertools

import numpy as np

from policyengine_us import Simulation

COUNTIES = ["MONTGOMERY_COUNTY_MD", "BALTIMORE_CITY_MD", "ANNE_ARUNDEL_COUNTY_MD", "FREDERICK_COUNTY_MD"]
REFUNDABLE = ["md_refundable_eitc", "md_refundable_cdcc", "md_ctc", "md_montgomery_eitc"]
CAPPED = [
    "md_non_refundable_eitc", "md_cdcc", "md_poverty_line_credit", "md_senior_tax_credit",
    "md_local_eitc", "md_local_poverty_line_credit",
]
TAX = ["md_income_tax_before_credits", "md_local_income_tax_before_credits"]
FINAL = [
    "md_income_tax", "md_local_income_tax_before_refundable_credits", "state_income_tax",
    "income_tax", "household_tax",
]
OTHER = ["md_must_file", "tax_unit_is_required_to_file", "md_gross_income", "md_minimum_filing_level", "md_taxable_income"]


def rows():
    wages = [0, 4_000, 9_000, 12_500, 15_000, 15_750, 17_000, 20_000, 23_000, 25_000, 30_000, 33_000, 45_000]
    out = []
    for status, wage in itertools.product(["SINGLE", "JOINT", "HEAD_OF_HOUSEHOLD", "SEPARATE"], wages):
        kids = {"SINGLE": [0], "JOINT": [0, 1, 3], "HEAD_OF_HOUSEHOLD": [1, 2], "SEPARATE": [0]}[status]
        for k in kids:
            out.append(dict(status=status, wage=wage, kids=k))
    for wage in wages:
        out.append(dict(status="SINGLE", wage=0, se=wage, kids=0))
        out.append(dict(status="HEAD_OF_HOUSEHOLD", wage=0, se=wage, kids=1))
        out.append(dict(status="SINGLE", wage=wage, ss=24_000, age=70, kids=0))
        out.append(dict(status="JOINT", wage=wage, ss=30_000, age=70, spouse_age=68, kids=0))
        out.append(dict(status="SINGLE", wage=wage, interest=2_000, age=20, dependent=True, kids=0))
        out.append(dict(status="HEAD_OF_HOUSEHOLD", wage=wage, kids=2, care=8_000))
        out.append(dict(status="SINGLE", wage=wage, blind=True, kids=0))
    return out


def situation(data, year, forced):
    s = {k: {} for k in ["people", "tax_units", "spm_units", "families", "marital_units", "households"]}
    for i, r in enumerate(data):
        head = f"head{i}"
        members = [head]
        s["people"][head] = {
            "age": {year: r.get("age", 40)},
            "employment_income": {year: r["wage"]},
            "self_employment_income": {year: r.get("se", 0)},
            "social_security": {year: r.get("ss", 0)},
            "taxable_interest_income": {year: r.get("interest", 0)},
            "is_blind": {year: r.get("blind", False)},
            "claimable_as_dependent_on_another_return": {year: r.get("dependent", False)},
        }
        couple = [head]
        if r["status"] == "JOINT":
            spouse = f"spouse{i}"
            s["people"][spouse] = {"age": {year: r.get("spouse_age", 40)}, "is_tax_unit_spouse": {year: True}}
            members.append(spouse)
            couple.append(spouse)
        s["marital_units"][f"m{i}"] = {"members": couple}
        for k in range(r["kids"]):
            child = f"child{i}_{k}"
            s["people"][child] = {"age": {year: 3 + 4 * k}, "is_tax_unit_dependent": {year: True}}
            members.append(child)
            s["marital_units"][f"m{i}_{k}"] = {"members": [child]}
        unit = {"members": members, "filing_status": {year: r["status"]}, "tax_unit_childcare_expenses": {year: r.get("care", 0)}}
        if forced:
            unit["md_must_file"] = {year: True}
        s["tax_units"][f"t{i}"] = unit
        s["spm_units"][f"s{i}"] = {"members": members}
        s["families"][f"f{i}"] = {"members": members}
        s["households"][f"h{i}"] = {"members": members, "state_code": {year: "MD"}, "county": {year: COUNTIES[i % 4]}}
    return s


TOL = 0.02
data = rows()
failures = 0
for year in [2021, 2022, 2023, 2024, 2025, 2026]:
    names = REFUNDABLE + CAPPED + TAX + FINAL + OTHER
    rule, plain = ({n: np.asarray(sim.calculate(n, year)).astype(float) for n in names}
                   for sim in (Simulation(situation=situation(data, str(year), f)) for f in (False, True)))
    must = rule["md_must_file"] > 0
    below = ~must
    checks = {}
    checks["filers at or above the level: nothing changes"] = all(
        np.abs(rule[n] - plain[n])[must].max() <= TOL for n in names)
    checks["below: State and county tax are zero"] = all((rule[n][below] == 0).all() for n in TAX)
    checks["below: credits capped at tax are zero"] = all((np.abs(rule[n][below]) <= TOL).all() for n in CAPPED)
    # Each refundable credit rises by no more than the State tax that no longer comes off it.
    removed = plain["md_income_tax_before_credits"]
    for n in ["md_refundable_eitc", "md_refundable_cdcc"]:
        rise = (rule[n] - plain[n])[below]
        checks[f"below: {n} rises by 0 to the removed tax"] = (rise >= -TOL).all() and (rise <= removed[below] + TOL).all()
    checks["below: md_ctc is unchanged"] = (np.abs(rule["md_ctc"] - plain["md_ctc"]) <= TOL).all()
    checks["nobody's Maryland or county tax rises"] = all((rule[n] <= plain[n] + TOL).all() for n in ["md_income_tax", "md_local_income_tax_before_refundable_credits"])
    checks["below: Maryland tax is minus the refundable credits"] = (np.abs(
        rule["md_income_tax"] + rule["md_refundable_eitc"] + rule["md_refundable_cdcc"] + rule["md_ctc"])[below] <= TOL).all()
    print(f"\n{year}: {len(data)} households, {int(below.sum())} below the level, "
          f"{int(((plain['md_income_tax_before_credits'] > 0) & below).sum())} of them had State tax before credits")
    for text, ok in checks.items():
        failures += not ok
        print("  ", "ok  " if ok else "FAIL", text)
    for n in names[:-5]:
        d = rule[n] - plain[n]
        moved = np.abs(d) > TOL
        if moved.any():
            print(f"   {n}: {int(moved.sum())} change, from {d.min():.2f} to {d.max():.2f}")
    fed = rule["tax_unit_is_required_to_file"] > 0
    for label, mask in [("federal return due, Maryland not", fed & below), ("Maryland return due, federal not", ~fed & must)]:
        print(f"   {label}: {int(mask.sum())}")
        for i in np.flatnonzero(mask)[:12] if year in (2025,) else []:
            print("     ", data[i], "gross", rule["md_gross_income"][i], "level", rule["md_minimum_filing_level"][i])
print("\nfailures:", failures)
raise SystemExit(bool(failures))
