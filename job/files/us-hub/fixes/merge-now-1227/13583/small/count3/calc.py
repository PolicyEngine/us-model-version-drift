"""calc.py <core> <tree> <out.json> <plain|pairs|defaults|single|nounits|bare> <here>: the model's Michigan child care aid for the made-up homes. Every home enters the same calculated variables, so all share a run."""
import json
import sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import every  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
MONTHS = ("2026-03", "2026-04", "2026-09", "2026-10", "2026-12")


def situation(homes, year, same_ids):
    s, y = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}, str(year)
    for n, h in enumerate(homes):
        t, row = f"h{n}_", {p["name"]: i + 1 + (0 if same_ids else 20 * n) for i, p in enumerate(h["people"])}
        returns, couples, done = {}, [], set()
        for p in h["people"]:
            ids = [row[q] for q in p["ids"]]
            v = {"age": p["age"], "person_id": row[p["name"]], "employment_income": p["wage"], "weekly_hours_worked_before_lsr": p["hours"], "tax_unit_role_input": p["role"],
                 "childcare_hours_per_week": 40 if p["care"] else 0, "pre_subsidy_childcare_expenses": 18000 if p["care"] else 0}
            for name, i in zip(("parent_1_id", "parent_2_id"), ids):
                v[name] = i
            if p.get("ssi"):
                v["receives_ssi"] = True
            if p["own"]:
                v["own_children_in_household"] = p["own"]
            if mode == "defaults":
                v = {"parent_1_id": 0, "parent_2_id": 0, "own_children_in_household": 0, "is_disabled": False, "receives_ssi": False, "is_in_secondary_school": False, **v}
            s["people"][t + p["name"]] = {k: {y: x} for k, x in v.items()}
            returns.setdefault(p["tu"], []).append(t + p["name"])
            if p["name"] not in done:
                pair = [p["name"]] + ([p["spouse"]] if p["spouse"] in row else [])
                done |= set(pair)
                couples.append([t + q for q in pair])
        everyone = [t + p["name"] for p in h["people"]]
        for i, m in enumerate(returns.values()):
            s["tax_units"][f"{t}r{i}"] = {"members": m, **({"cohabitating_spouses": {y: False}} if mode == "defaults" else {})}
        for i, m in enumerate(couples):
            s["marital_units"][f"{t}m{i}"] = {"members": m}
        s["families"][t] = {"members": everyone}
        s["spm_units"][t] = {"members": everyone, **({"mi_ccap_enrolled": {y: True}} if h.get("enrolled") else {})}
        s["households"][t] = {"members": everyone, "state_code": {y: "MI"}}
    if mode in ("nounits", "bare"):  # nobody lists marital units; bare: nobody enters the roles on the tax return either
        del s["marital_units"]
    if mode == "bare":
        for v in s["people"].values():
            del v["tax_unit_role_input"]
    return s


def run(homes, take, same_ids=False):
    found = {}
    for year in (2026, 2025):
        sim = Simulation(tax_benefit_system=SYSTEM, situation=situation(homes, year, same_ids))
        a = np.asarray(sim.calculate("mi_child_care_subsidies", year), float)
        found[str(year)] = [round(float(a[i]), 2) for i in take]
        if year == 2026:
            for m in MONTHS:
                a = np.asarray(sim.calculate("mi_ccap", m), float)
                found[m] = [round(float(a[i]), 2) for i in take]
            size = np.asarray(sim.calculate("mi_ccap_program_group_size", "2026-10"))
            found["size"] = [int(size[i]) for i in take]
            waived = np.asarray(sim.calculate("mi_ccap_child_income_waived", "2026-10"))
            print(mode, "people without an income test:", int(waived.sum()), flush=True)
    return [{k: v[j] for k, v in found.items()} for j in range(len(take))]


homes = every.homes()
if mode == "single":
    pick = [i for i, h in enumerate(homes) if h["kind"] != "drawn"] + [i for i, h in enumerate(homes) if h["kind"] == "drawn"][::40]
    rows = {i: run([homes[i]], [0], True)[0] for i in pick}
elif mode == "pairs":  # another household with the same ids before each home
    other = homes[7:] + homes[:7]
    batch = [x for pair in zip(other, homes) for x in pair]
    rows = dict(enumerate(run(batch, range(1, len(batch), 2), True)))
else:
    rows = dict(enumerate(run(homes, range(len(homes)))))
json.dump(rows, open(out, "w"))
print(mode, len(rows), "homes", flush=True)
