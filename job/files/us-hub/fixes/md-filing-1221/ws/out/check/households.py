"""Households at the edges of Maryland's filing rule: the change against main.

Main is reproduced by putting back the old `defined_for` line in the two gated files,
in a child process. Expected numbers were worked by hand from the booklets.
"""
import json
import pathlib
import subprocess
import sys

import numpy as np
import policyengine_us

ROOT = pathlib.Path(policyengine_us.__file__).resolve().parent
TAX = ROOT / "variables/gov/states/md/tax/income"
GATED = [TAX / "md_income_tax_before_credits.py", TAX / "local/md_local_income_tax_before_credits.py"]
NEW, OLD = 'defined_for = "md_must_file"', "defined_for = StateCode.MD"

# name, year, status, county, people (head, spouse, kids)
H = [
    ("A1 2021 single 12,549", 2021, "SINGLE", "BALTIMORE_COUNTY_MD", [dict(age=40, employment_income=12_549)]),
    ("A2 2021 single 12,550", 2021, "SINGLE", "BALTIMORE_COUNTY_MD", [dict(age=40, employment_income=12_550)]),
    ("A3 2022 joint one 65+ 27,299", 2022, "JOINT", "HOWARD_COUNTY_MD", [dict(age=66, taxable_interest_income=27_299), dict(age=60)]),
    ("A4 2022 joint one 65+ 27,300", 2022, "JOINT", "HOWARD_COUNTY_MD", [dict(age=66, taxable_interest_income=27_300), dict(age=60)]),
    ("A5 2023 HOH 66 22,649", 2023, "HEAD_OF_HOUSEHOLD", "PRINCE_GEORGE_S_COUNTY_MD", [dict(age=66, employment_income=22_649), dict(age=8, dep=True)]),
    ("A6 2023 HOH 66 22,650", 2023, "HEAD_OF_HOUSEHOLD", "PRINCE_GEORGE_S_COUNTY_MD", [dict(age=66, employment_income=22_650), dict(age=8, dep=True)]),
    ("A7 2024 surviving spouse 29,199", 2024, "SURVIVING_SPOUSE", "TALBOT_COUNTY_MD", [dict(age=45, employment_income=29_199), dict(age=10, dep=True)]),
    ("A7b 2024 surviving spouse 29,200", 2024, "SURVIVING_SPOUSE", "TALBOT_COUNTY_MD", [dict(age=45, employment_income=29_200), dict(age=10, dep=True)]),
    ("A11 2023 self-employed 13,849", 2023, "SINGLE", "BALTIMORE_COUNTY_MD", [dict(age=40, self_employment_income=13_849)]),
    ("A12 2026 single 16,099", 2026, "SINGLE", "BALTIMORE_CITY_MD", [dict(age=40, employment_income=16_099)]),
    ("A12b 2026 single 16,100", 2026, "SINGLE", "BALTIMORE_CITY_MD", [dict(age=40, employment_income=16_100)]),
    ("A13 2026 separate 67 16,099", 2026, "SEPARATE", "BALTIMORE_CITY_MD", [dict(age=67, employment_income=16_099)]),
    ("A13b 2026 separate 67 16,100", 2026, "SEPARATE", "BALTIMORE_CITY_MD", [dict(age=67, employment_income=16_100)]),
    ("A8 2025 single 67 SS 30,000 interest 17,749", 2025, "SINGLE", "BALTIMORE_CITY_MD", [dict(age=67, social_security=30_000, taxable_interest_income=17_749)]),
    ("A8b 2025 single 67 SS 30,000 interest 17,750", 2025, "SINGLE", "BALTIMORE_CITY_MD", [dict(age=67, social_security=30_000, taxable_interest_income=17_750)]),
    ("A9 2025 joint 70/70 SS 40,000 interest 34,699", 2025, "JOINT", "MONTGOMERY_COUNTY_MD", [dict(age=70, social_security=20_000, taxable_interest_income=34_699), dict(age=70, social_security=20_000)]),
    ("A9b 2025 joint 70/70 SS 40,000 interest 34,700", 2025, "JOINT", "MONTGOMERY_COUNTY_MD", [dict(age=70, social_security=20_000, taxable_interest_income=34_700), dict(age=70, social_security=20_000)]),
    ("A10 2025 joint business 40,000, rental loss 15,000", 2025, "JOINT", "BALTIMORE_CITY_MD", [dict(age=40, self_employment_income=40_000), dict(age=38, rental_income=-15_000)]),
    ("A14 2025 dependent 70 interest 17,749", 2025, "SINGLE", "BALTIMORE_CITY_MD", [dict(age=70, taxable_interest_income=17_749, claimable_as_dependent_on_another_return=True)]),
    ("A14b 2025 dependent 20 wages 15,750, US bonds 3,000", 2025, "SINGLE", "BALTIMORE_CITY_MD", [dict(age=20, employment_income=15_750, taxable_interest_income=3_000, us_govt_interest_person=3_000, claimable_as_dependent_on_another_return=True)]),
    ("A15 2025 HOH 23,000, teen earns 9,000", 2025, "HEAD_OF_HOUSEHOLD", "BALTIMORE_CITY_MD", [dict(age=40, employment_income=23_000), dict(age=16, dep=True, employment_income=9_000)]),
    ("A17 2025 joint 3 kids 31,499", 2025, "JOINT", "ANNE_ARUNDEL_COUNTY_MD", [dict(age=40, employment_income=31_499), dict(age=38), dict(age=9, dep=True), dict(age=11, dep=True), dict(age=13, dep=True)]),
    ("A17b 2025 joint 3 kids 31,500", 2025, "JOINT", "ANNE_ARUNDEL_COUNTY_MD", [dict(age=40, employment_income=31_500), dict(age=38), dict(age=9, dep=True), dict(age=11, dep=True), dict(age=13, dep=True)]),
    ("A19 2025 HOH baby 20,000", 2025, "HEAD_OF_HOUSEHOLD", "MONTGOMERY_COUNTY_MD", [dict(age=24, employment_income=20_000), dict(age=1, dep=True)]),
    ("A20 2025 single no income", 2025, "SINGLE", "BALTIMORE_CITY_MD", [dict(age=40)]),
    ("A18 2025 Virginia single 15,000", 2025, "SINGLE", None, [dict(age=40, employment_income=15_000)]),
]
SHOW = ["md_gross_income", "md_minimum_filing_level", "md_must_file", "tax_unit_is_required_to_file", "md_taxable_income", "md_income_tax_before_credits",
        "eitc", "md_refundable_eitc", "md_refundable_cdcc", "md_ctc", "md_montgomery_eitc", "md_senior_tax_credit", "md_income_tax",
        "md_local_income_tax_before_credits", "md_local_income_tax_before_refundable_credits", "income_tax", "state_income_tax", "household_tax"]
# (household, variable, before, after), by hand.
HAND = [
    ("A1", "md_income_tax_before_credits", 302.166, 0), ("A1", "md_income_tax", -227.834, -530), ("A1", "md_local_income_tax_before_credits", 238.933, 0),
    ("A2", "md_income_tax_before_credits", 302.206, 302.206), ("A2", "md_income_tax", -227.794, -227.794),
    ("A3", "md_income_tax_before_credits", 698.197, 0), ("A3", "md_income_tax", 0, 0), ("A3", "md_local_income_tax_before_refundable_credits", 505.733, 0),
    ("A4", "md_local_income_tax_before_refundable_credits", 505.76, 505.76),
    ("A5", "md_income_tax_before_credits", 507.953, 0), ("A5", "md_refundable_eitc", 1211.488, 1719.440), ("A5", "md_local_income_tax_before_credits", 377.568, 0),
    ("A6", "md_income_tax_before_credits", 508.0, 508.0), ("A6", "md_refundable_eitc", 1211.368, 1211.368),
    ("A7", "md_income_tax_before_credits", 822.410, 0), ("A7", "md_refundable_eitc", 607.535, 1429.945), ("A7", "md_local_income_tax_before_credits", 442.060, 0),
    ("A11", "md_income_tax_before_credits", 315.15, 0), ("A11", "md_income_tax", -49.95, -365.10),
    ("A8", "md_gross_income", 17_749, 17_749), ("A8", "md_income_tax_before_credits", 431.953, 0), ("A8", "md_local_income_tax_before_refundable_credits", 326.368, 0),
    ("A9", "md_income_tax_before_credits", 878.453, 0), ("A9", "md_local_income_tax_before_refundable_credits", 627.168, 0),
    ("A10", "md_gross_income", 40_000, 40_000), ("A10", "md_must_file", 1, 1),
    ("A14", "md_must_file", 0, 0), ("A14b", "md_gross_income", 15_750, 15_750), ("A14b", "md_must_file", 1, 1),
    ("A15", "md_gross_income", 23_000, 23_000), ("A15", "md_income_tax_before_credits", 417.75, 0), ("A15", "md_income_tax", -1529.85, -1947.60),
    ("A17", "md_income_tax_before_credits", 365.453, 0), ("A17", "md_refundable_eitc", 3157.73, 3523.18), ("A17", "md_local_income_tax_before_credits", 237.573, 0),
    ("A19", "md_income_tax", -1922.35, -2197.60), ("A19", "md_montgomery_eitc", 936.516, 1090.656),
    ("A20", "md_income_tax", 0, 0), ("A18", "md_must_file", 0, 0), ("A18", "md_income_tax", 0, 0),
]


def situation(rows, year):
    y = str(year)
    s = {k: {} for k in ["people", "tax_units", "spm_units", "families", "marital_units", "households"]}
    for i, (_, _, status, county, people) in enumerate(rows):
        members, couple = [], []
        for j, p in enumerate(people):
            p = dict(p)
            dep = p.pop("dep", False)
            n = f"p{i}_{j}"
            members.append(n)
            s["people"][n] = {k: {y: v} for k, v in p.items()}
            s["people"][n]["is_tax_unit_dependent"] = {y: dep}
            s["people"][n]["is_tax_unit_head"] = {y: j == 0}
            s["people"][n]["is_tax_unit_spouse"] = {y: j == 1 and not dep}
            if dep:
                s["marital_units"][f"m{n}"] = {"members": [n]}
            else:
                couple.append(n)
        s["marital_units"][f"m{i}"] = {"members": couple}
        s["tax_units"][f"t{i}"] = {"members": members, "filing_status": {y: status}}
        s["spm_units"][f"s{i}"] = {"members": members}
        s["families"][f"f{i}"] = {"members": members}
        s["households"][f"h{i}"] = {"members": members, "state_code": {y: "MD" if county else "VA"}, **({"county": {y: county}} if county else {})}
    return s


def child(path):
    from policyengine_us import Simulation

    out = {"show": {}, "all": {}, "errors": 0}
    for year in sorted({h[1] for h in H}):
        rows = [h for h in H if h[1] == year]
        sim = Simulation(situation=situation(rows, year))
        for name in SHOW:
            v = np.asarray(sim.calculate(name, year)).astype(float)
            for r, x in zip(rows, v):
                out["show"].setdefault(r[0], {})[name] = float(x)
        if year == 2025:
            skipped = []
            for name, var in sim.tax_benefit_system.variables.items():
                if var.value_type not in (float, int, bool):
                    try:
                        out["all"][name] = [str(x) for x in np.asarray(sim.calculate(name, year).decode() if hasattr(sim.calculate(name, year), "decode") else sim.calculate(name, year))]
                    except Exception:
                        skipped.append(name)
                    continue
                for period in (year, f"{year}-06"):
                    try:
                        out["all"][name] = [float(x) for x in np.asarray(sim.calculate(name, period)).astype(float)]
                        break
                    except Exception:
                        continue
                else:
                    skipped.append(name)
            out["errors"] = skipped
    pathlib.Path(path).write_text(json.dumps(out))


def run(path):
    done = subprocess.run([sys.executable, __file__, "child", path], capture_output=True, text=True)
    if done.returncode:
        print(done.stderr[-3000:])
        raise SystemExit(1)
    return json.loads(pathlib.Path(path).read_text())


if len(sys.argv) > 1 and sys.argv[1] == "child":
    child(sys.argv[2])
    raise SystemExit(0)

after = run("after.json")
texts = [g.read_text() for g in GATED]
try:
    for g, t in zip(GATED, texts):
        assert t.count(NEW) == 1
        g.write_text(t.replace(NEW, OLD))
    before = run("before.json")
finally:
    for g, t in zip(GATED, texts):
        g.write_text(t)

for name, *_ in H:
    b, a = before["show"][name], after["show"][name]
    print("\n" + name)
    print("   ", "; ".join(f"{k} {b[k]:,.2f}" + ("" if abs(a[k] - b[k]) < 0.005 else f" -> {a[k]:,.2f}") for k in SHOW))
bad = 0
print()
for key, var, b, a in HAND:
    name = next(h[0] for h in H if h[0].split()[0] == key)
    gb, ga = before["show"][name][var], after["show"][name][var]
    ok = abs(gb - b) <= 0.03 and abs(ga - a) <= 0.03
    bad += not ok
    print("ok  " if ok else "DIFF", key, var, "hand", b, a, "model", round(gb, 3), round(ga, 3))
print("hand mismatches:", bad)
print("\nvariables calculated:", len(after["all"]), "skipped:", len(after["errors"]), after["errors"][:40])
print("variables that differ in 2025:")
for name, a in after["all"].items():
    b = before["all"].get(name)
    if b is None or len(b) != len(a):
        print("  shape", name)
    elif isinstance(a[0], str):
        if a != b:
            print("  ", name, "text differs")
    else:
        d = np.array(a) - np.array(b)
        if np.nanmax(np.abs(d)) > 0.005:
            print(f"   {name}: {int((np.abs(d) > 0.005).sum())} of {len(d)}, {np.nanmin(d):,.2f} to {np.nanmax(d):,.2f}")
