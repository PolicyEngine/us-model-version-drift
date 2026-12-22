"""python worker.py <checkout> <out.npz>: the model's answers for the made-up tax units and the hand-worked cases."""
import json, sys, time
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import population  # noqa: E402
import cases  # noqa: E402
import policyengine_us  # noqa: E402
from policyengine_us import Simulation  # noqa: E402
from policyengine_us.system import system  # noqa: E402

root, target = sys.argv[1], Path(sys.argv[2])
assert policyengine_us.__file__.startswith(root + "/"), policyengine_us.__file__
import policyengine_core  # noqa: E402
print("model", policyengine_us.__file__, "core", policyengine_core.__file__, flush=True)
PERSON = ["qualified_business_income", "sstb_qualified_business_income", "qbid_amount", "qualified_business_income_deduction_person",
          "self_employment_tax_ald_person", "self_employed_health_insurance_ald_person", "self_employed_pension_contribution_ald_person",
          "is_tax_unit_dependent", "ia_qbi_deduction", "partnership_s_corp_income"]
UNIT = ["qualified_business_income_deduction", "taxable_income_less_qbid", "section_199a_net_capital_gain", "taxable_income", "income_tax",
        "mo_business_income_deduction", "taxsim_pbusinc", "taxsim_sbusinc"]
NEW = ["passive_qualified_business_income", "passive_sstb_qualified_business_income"]
out = {}


def situation(units, year, passive=True):
    people, groups = {}, {k: {} for k in ("tax_units", "families", "spm_units", "households", "marital_units")}
    for i, unit in enumerate(units):
        ids = []
        for role, values in unit["members"]:
            name = f"{role}{i}"
            ids.append(name)
            row = {"age": {year: 10 if role == "dependent" else 45}}
            for key, value in values.items():
                if key == "passive_partnership_s_corp_income":
                    # The unit's partnership and S corporation income keeps its passive part in both runs.
                    value = value if passive else 0.0
                row[key] = {year: value}
            if values.get("passive_partnership_s_corp_income"):
                row["s_corp_income"] = {year: round(values["s_corp_income"] + values["passive_partnership_s_corp_income"], 2)}
            people[name] = row
        groups["tax_units"][f"t{i}"] = {"members": ids, "filing_status": {year: unit["status"]}}
        for g in ("families", "spm_units"):
            groups[g][f"{g}{i}"] = {"members": ids}
        groups["households"][f"h{i}"] = {"members": ids, "state_code": {year: unit["state"]}}
        filers = [n for n in ids if not n.startswith("dependent")]
        groups["marital_units"][f"m{i}"] = {"members": filers}
        for n in ids:
            if n not in filers:
                groups["marital_units"][f"md{i}{n}"] = {"members": [n]}
    return {"people": people, **groups}


for year in (2025, 2026, 2027):
    units = population.units(year)
    for passive in (True, False):
        start = time.time()
        sim = Simulation(situation=situation(units, year, passive))
        tag = f"{year}_{'passive' if passive else 'none'}_"
        for name in PERSON + UNIT + [n for n in NEW if n in system.variables]:
            out[tag + name] = np.asarray(sim.calculate(name, year))
        out[tag + "tax_unit"] = np.asarray(sim.populations["tax_unit"].members_entity_id)
        print(tag, len(units), "units", len(out[tag + "qbid_amount"]), "people", round(time.time() - start), "s", flush=True)
np.savez(target, **out)

answers = {}
for name, case in cases.CASES.items():
    sim = Simulation(situation=cases.situation(case))
    year = case["year"]
    row = {"deduction": float(np.asarray(sim.calculate("qualified_business_income_deduction", year))[0])}
    for variable in ["qualified_business_income", "sstb_qualified_business_income", "passive_partnership_s_corp_income", "partnership_s_corp_income"] + [n for n in NEW if n in system.variables]:
        row[variable] = [float(v) for v in np.asarray(sim.calculate(variable, year))]
    answers[name] = row
p = system.parameters
growth = {}
for label, path in (("total", system.variables["s_corp_income"].uprating), ("passive", system.variables["passive_partnership_s_corp_income"].uprating)):
    node = p
    for part in path.split("."):
        node = getattr(node, part)
    growth[label] = {"index": path, **{str(y): float(node(f"{y}-01-01")) for y in (2023, 2024, 2025, 2026, 2027, 2028)}}
answers["_growth"] = growth
answers["_variables"] = sorted(system.variables)
answers["_new"] = {n: {k: str(getattr(system.variables[n], k)) for k in ("label", "documentation", "defined_for", "definition_period", "unit", "reference", "uprating")} for n in NEW if n in system.variables}
target.with_suffix(".json").write_text(json.dumps(answers))
print("hand cases done", flush=True)
