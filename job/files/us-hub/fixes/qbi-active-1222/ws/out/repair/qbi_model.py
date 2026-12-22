"""python qbi_model.py <checkout> <out.npz>: the model's answers for the made-up tax units and a few hand-worked households."""
import json, sys, time
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qbi_extra  # noqa: E402
import policyengine_us  # noqa: E402
from policyengine_us import Simulation  # noqa: E402
from policyengine_us.system import system  # noqa: E402

root, target = sys.argv[1], Path(sys.argv[2])
assert policyengine_us.__file__.startswith(root + "/"), policyengine_us.__file__
P = "passive_partnership_s_corp_income"
PERSON = ["qualified_business_income", "sstb_qualified_business_income", "qbid_amount", "self_employment_tax_ald_person",
          "self_employed_health_insurance_ald_person", "self_employed_pension_contribution_ald_person", "is_tax_unit_dependent"]
UNIT = ["qualified_business_income_deduction", "taxable_income_less_qbid", "section_199a_net_capital_gain", "income_tax"]
out = {}


def situation(units, year):
    people, groups = {}, {k: {} for k in ("tax_units", "families", "spm_units", "households", "marital_units")}
    for i, unit in enumerate(units):
        ids = [f"{role}{i}" for role, _ in unit["members"]]
        for name, (role, values) in zip(ids, unit["members"]):
            values = dict(values)
            values["s_corp_income"] = round(values["s_corp_income"] + values[P], 2)  # the passive part belongs to the total
            people[name] = {"age": {year: 10 if role == "dependent" else 45}, **{k: {year: v} for k, v in values.items()}}
        groups["tax_units"][f"t{i}"] = {"members": ids, "filing_status": {year: unit["status"]}}
        for g in ("families", "spm_units"):
            groups[g][f"{g}{i}"] = {"members": ids}
        groups["households"][f"h{i}"] = {"members": ids, "state_code": {year: "TX"}}
        groups["marital_units"][f"m{i}"] = {"members": [n for n in ids if not n.startswith("dependent")]}
        for n in ids:
            if n.startswith("dependent"):
                groups["marital_units"][f"d{i}"] = {"members": [n]}
    return {"people": people, **groups}


for year in (2025, 2026, 2027):
    start, units = time.time(), qbi_extra.units(year)
    sim = Simulation(situation=situation(units, year))
    for name in PERSON + UNIT:
        out[f"{year}_{name}"] = np.asarray(sim.calculate(name, year))
    print(year, len(units), "units", round(time.time() - start), "s", flush=True)
np.savez(target, **out)

E, F = "estate_income", "estate_income_would_be_qualified"
HOUSEHOLDS = {  # inputs, the year they are entered for, and the 2026 deduction the rule gives, worked out by hand
    "S corp 1,000 all passive": ({"s_corp_income": 1000, P: 1000}, 2026, 200),
    "S corp 1,000 active": ({"s_corp_income": 1000}, 2026, 400),
    "S corp 500 after a passive loss of 500": ({"s_corp_income": 500, P: -500}, 2026, 400),
    "farm rent 1,000": ({"farm_rent_income": 1000}, 2026, 200),
    "farm rent loss 500 beside 1,000 active": ({"farm_rent_income": -500, "s_corp_income": 1000}, 2026, 400),
    "rental 1,000 counts as active": ({"rental_income": 1000}, 2026, 400),
    "estate 1,000 passive, qualified": ({E: 1000, "passive_estate_income": 1000, F: True}, 2026, 200),
    "estate 1,000 not passive, qualified": ({E: 1000, F: True}, 2026, 400),
    "rental 600 and estate 600 passive": ({"rental_income": 600, E: 600, "passive_estate_income": 600, F: True}, 2026, 240),
    "2024 wholly passive S corp loss 50,000": ({"s_corp_income": -50_000, P: -50_000}, 2024, 0),
    "2024 wholly passive estate loss 50,000": ({E: -50_000, "passive_estate_income": -50_000, F: True}, 2024, 0),
}
rows = {}
for name, (values, entered, want) in HOUSEHOLDS.items():
    person = {"age": {2026: 40}, "employment_income": {2026: 50_000}, **{k: {(2026 if isinstance(v, bool) else entered): v} for k, v in values.items()}}
    sim = Simulation(situation={"people": {"p": person}, "tax_units": {"t": {"members": ["p"]}}, "households": {"h": {"members": ["p"], "state_code": {2026: "TX"}}}})
    rows[name] = {"rule": want, **{v: round(float(np.asarray(sim.calculate(v, 2026))[0]), 2) for v in ("qualified_business_income_deduction", "taxable_income", "income_tax")}}
rows["_indexes"] = {v: system.variables[v].uprating for v in ("s_corp_income", P, E, "passive_estate_income")}
target.with_suffix(".json").write_text(json.dumps(rows, indent=1))
