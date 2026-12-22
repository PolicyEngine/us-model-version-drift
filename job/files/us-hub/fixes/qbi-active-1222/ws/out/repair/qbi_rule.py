"""Compares main with the change, and the change with the rule in 26 U.S.C. 199A(i), written here separately from the model."""
import json, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import qbi_extra  # noqa: E402

a, b = (np.load(HERE / f"answers_{n}.npz") for n in ("main", "change"))
START = {2026: {"JOINT": 403_500, "SEPARATE": 201_775}, 2027: {"JOINT": 416_600, "SEPARATE": 208_325}}
OTHER = {2026: 201_750, 2027: 208_300}
LAW = {2026: (1000, 400), 2027: (1030, 415)}
P, PE = "passive_partnership_s_corp_income", "passive_estate_income"


def active_total(unit, year, taxable, costs):
    kept = 1 - min(1, max(0, taxable - START[year].get(unit["status"], OTHER[year])) / (150_000 if unit["status"] == "JOINT" else 75_000))
    total = 0.0
    for (role, v), cost in zip(unit["members"], costs):
        if role == "dependent":
            continue
        business = v["self_employment_income"] + v["farm_operations_income"] + v["rental_income"]  # farm rent is passive
        if v["partnership_s_corp_income_would_be_qualified"]:
            business += v["partnership_income"] + v["s_corp_income"]  # the active part: the passive part is added to the input later
        if v["estate_income_would_be_qualified"]:
            business += v["estate_income"] - v[PE]
        service = v["sstb_self_employment_income"] if v["sstb_self_employment_income_would_be_qualified"] else 0.0
        gains = max(business, 0) + max(service, 0)
        if gains > 0:
            business, service = business - cost * max(business, 0) / gains, service - cost * max(service, 0) / gains
        if not v["business_is_qualified"]:
            business = 0.0
        if v["business_is_sstb"]:
            service, business = service + business, 0.0
        total += business + kept * service
    return total


bad = 0
for year in (2025, 2026, 2027):
    units, seen, wrong, moved, no_passive_moved, no_passive = qbi_extra.units(year), 0, [], 0, [], 0
    g = lambda z, n: z[f"{year}_{n}"]
    for n in ("qualified_business_income", "sstb_qualified_business_income", "qbid_amount"):
        same = np.array_equal(g(a, n), g(b, n))
        bad += not same
        print(year, n, "bit for bit the same" if same else "DIFFERS")
    cost = sum(g(b, n).astype(float) for n in ("self_employment_tax_ald_person", "self_employed_health_insurance_ald_person", "self_employed_pension_contribution_ald_person"))
    old, new = g(a, "qualified_business_income_deduction"), g(b, "qualified_business_income_deduction")
    for i, unit in enumerate(units):
        rows = slice(seen, seen + len(unit["members"]))
        seen += len(unit["members"])
        filer = np.array([r != "dependent" for r, _ in unit["members"]])
        assert (g(b, "is_tax_unit_dependent")[rows] == ~filer).all()
        taxable = float(g(b, "taxable_income_less_qbid")[i])
        want = min(float((g(b, "qbid_amount")[rows].astype(float) * filer).sum()), 0.2 * max(0, taxable - float(g(b, "section_199a_net_capital_gain")[i])))
        total = None
        if year in LAW:
            total = active_total(unit, year, taxable, cost[rows])
            if round(total, 2) >= LAW[year][0]:
                want = max(want, LAW[year][1])
        if abs(want - new[i]) > 0.02:
            wrong.append((i, unit["status"], float(old[i]), float(new[i]), round(want, 2), total))
        moved += old[i] != new[i]
        if not any(v[P] or v[PE] or v["farm_rent_income"] for _, v in unit["members"]):
            no_passive += 1
            if old[i] != new[i]:
                no_passive_moved.append((i, float(old[i]), float(new[i]), total))
    print(year, len(units), "units | deductions the change moved", int(moved), "| differ from the rule", len(wrong), wrong[:6], "| units with no passive income", no_passive, "of which moved", no_passive_moved)
m, c = (json.loads((HERE / f"answers_{n}.json").read_text()) for n in ("main", "change"))
for name in c:
    if name != "_indexes":
        ok = abs(c[name]["rule"] - c[name]["qualified_business_income_deduction"]) < 0.02
        bad += not ok
        print("ok  " if ok else "BAD ", name, "| main", m[name], "| change", c[name])
print("growth indexes, main", m["_indexes"], "\ngrowth indexes, change", c["_indexes"])
