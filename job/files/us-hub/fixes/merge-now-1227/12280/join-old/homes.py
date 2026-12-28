"""homes.py <tree> <out.json>: pairs that the marital unit helper builds for drawn homes, and New Mexico amounts for drawn homes. The same draws in every tree."""
import copy, json, sys
import numpy as np
from policyengine_us import CountryTaxBenefitSystem, Simulation
from policyengine_us.tools.marital_units import infer_missing_marital_units
from policyengine_us.tools.tax_unit_roles import complete_missing_tax_unit_roles

system = CountryTaxBenefitSystem()
rng = np.random.default_rng(12280)
pick = lambda options, p=None: options[rng.choice(len(options), p=p)]
out = {"pairs": [], "homes": []}

# 1. Pairs only. "blank" homes enter no role by tax_unit_role_input and no parent id (0 and UNSPECIFIED are the defaults).
for number in range(12000):
    kind = "blank" if number < 8000 else "roles" if number < 11000 else "parents"
    n = int(rng.integers(1, 6)); names = [f"p{i}" for i in range(n)]
    people, filled = {}, rng.random() < 0.4
    for i, name in enumerate(names):
        person = {"age": int(pick([3, 12, 17, 18, 20, 23, 30, 40, 45, 64, 65, 70, 88]))} if rng.random() < 0.95 else {}
        for variable, chance in (("is_separated", 0.04), ("is_tax_unit_dependent", 0.15), ("is_tax_unit_head", 0.12), ("is_tax_unit_spouse", 0.06), ("is_full_time_student", 0.05)):
            if rng.random() < chance: person[variable] = bool(rng.random() < 0.8)
        if filled: person.update({"tax_unit_role_input": "UNSPECIFIED", "parent_1_id": 0, "parent_2_id": 0, "is_separated": person.get("is_separated", False)})
        people[name] = person
    units = int(rng.integers(1, min(3, n) + 1)); where = [i if i < units else int(rng.integers(units)) for i in range(n)]
    tax_units = {}
    for u in range(units):
        unit = {"members": [names[i] for i in range(n) if where[i] == u]}
        if rng.random() < 0.8: unit["filing_status"] = str(pick(["SEPARATE", "JOINT", "SINGLE", "HEAD_OF_HOUSEHOLD"], [0.7, 0.1, 0.1, 0.1]))
        if filled or rng.random() < 0.2: unit["cohabitating_spouses"] = bool(rng.random() < (0.05 if filled else 0.5))
        tax_units[f"t{u}"] = unit
    split = n > 1 and rng.random() < 0.1
    situation = {"people": people, "tax_units": tax_units, "households": {"h0": {"members": names[:-1]}, "h1": {"members": names[-1:]}} if split else {"h0": {"members": names}}}
    if rng.random() < 0.1: situation["families"] = {"f": {"members": names, "is_married": bool(rng.random() < 0.5)}}
    if kind == "roles":
        complete = rng.random() < 0.8
        for unit in tax_units.values():
            if rng.random() < 0.2: continue
            order = list(rng.permutation(unit["members"]))
            for i, name in enumerate(order):
                if complete or rng.random() < 0.6: people[name]["tax_unit_role_input"] = "HEAD" if i == 0 else "SPOUSE" if i == 1 and rng.random() < 0.4 else "DEPENDENT"
    if kind == "parents":
        for i, name in enumerate(names): people[name]["person_id"] = i + 1
        for name in names:
            if rng.random() < 0.4: people[name]["parent_1_id"] = int(rng.integers(1, n + 1))
    given = copy.deepcopy(situation)
    try:
        made = infer_missing_marital_units(complete_missing_tax_unit_roles(situation, "2025"), "2025", system).get("marital_units")
    except Exception as error:
        made = repr(error)[:80]
    out["pairs"].append([kind, given, made])

# 2. New Mexico homes, one simulation for each kind and way of paying for the home, because entered calculated variables are shared.
WANT = ["nm_property_tax_rebate_eligible", "nm_property_tax_rebate", "nm_modified_gross_income", "nm_net_capital_gains_deduction", "nm_income_tax"]
def adult(age):
    person = {"age": {"2025": age}, "takes_up_ssi_if_eligible": {"2025": False}}
    kind = rng.random()
    if kind < 0.75: person["social_security_retirement"] = {"2025": int(rng.integers(0, 15000))}
    if kind > 0.6: person["employment_income"] = {"2025": int(rng.integers(0, 12000))}
    if rng.random() < 0.15: person["long_term_capital_gains"] = {"2025": int(rng.integers(0, 6000))}
    return person
KINDS = ["single", "joint", "separate", "separate filled", "separate and adult child by role", "separate with parent id", "two singles"]
for kind in KINDS:
    for tenure in ("owner", "gross rent", "own rent"):
        state = {k: {} for k in ("people", "tax_units", "spm_units", "families", "households")}; twin = copy.deepcopy(state); index = []
        for h in range(120):
            first, second = int(rng.integers(62, 90)), int(rng.integers(60, 90)); a, b, c = f"h{h}a", f"h{h}b", f"h{h}c"
            people = {a: adult(first)}
            if kind != "single": people[b] = adult(second)
            if "adult child" in kind: people[c] = {"age": {"2025": 22}, "takes_up_ssi_if_eligible": {"2025": False}}
            for name in (a, b):
                if name in people and (name == a or rng.random() < 0.4):
                    if tenure == "owner": people[name]["real_estate_taxes"] = {"2025": int(rng.integers(50, 1600))}
                    else: people[name]["pre_subsidy_rent" if tenure == "gross rent" else "rent"] = {"2025": int(rng.integers(1200, 12000))}
            if "adult child" in kind:
                for name, role in ((a, "HEAD"), (b, "HEAD"), (c, "DEPENDENT")): people[name]["tax_unit_role_input"] = {"2025": role}
            if "parent id" in kind:
                people[a].update({"age": {"2025": 88}, "person_id": {"2025": 10 * h + 1}}); people[b].update({"age": {"2025": 66}, "person_id": {"2025": 10 * h + 2}, "parent_1_id": {"2025": 10 * h + 1}})
            if kind == "separate filled":
                for name in (a, b): people[name].update({"tax_unit_role_input": {"2025": "UNSPECIFIED"}, "parent_1_id": {"2025": 0}, "parent_2_id": {"2025": 0}, "is_separated": {"2025": False}})
            status = {"single": "SINGLE", "joint": "JOINT", "two singles": "SINGLE"}.get(kind, "SEPARATE")
            groups = [[n for n in people]] if kind in ("single", "joint") else [[n for n in (a, c) if n in people], [b]]
            for target, returns, entered in ((state, groups, status), (twin, [list(people)], "JOINT")):
                target["people"].update(copy.deepcopy(people) if target is state else {n: {k: v for k, v in p.items() if k != "tax_unit_role_input"} for n, p in copy.deepcopy(people).items()})
                for i, members in enumerate(returns):
                    unit = {"members": members, "filing_status": {"2025": entered}}
                    if kind == "separate filled" and target is state: unit["cohabitating_spouses"] = {"2025": False}
                    target["tax_units"][f"h{h}t{i}"] = unit
                for plural in ("spm_units", "families"): target[plural][f"h{h}"] = {"members": list(people)}
                target["households"][f"h{h}"] = {"members": list(people), "state_name": {"2025": "NM"}}
            index.append([first if "parent id" not in kind else 88, second if "parent id" not in kind else 66])
        sim = Simulation(situation=state); values = {v: np.asarray(sim.calculate(v, 2025), dtype=float) for v in WANT}
        net = np.asarray(sim.calculate("household_net_income", 2025), dtype=float); sizes = 1 if kind in ("single", "joint") else 2
        law = None
        if kind in ("separate", "separate filled", "separate and adult child by role"):  # NMSA 7-2-18(E): half of what the joint return would have been allowed
            law = np.asarray(Simulation(situation=twin).calculate("nm_property_tax_rebate", 2025), dtype=float)
        for h, ages in enumerate(index):
            span = slice(h * sizes, (h + 1) * sizes)
            out["homes"].append({"kind": kind, "tenure": tenure, "ages": ages, "net": round(float(net[h]), 2), **{v: [round(float(x), 2) for x in values[v][span]] for v in WANT}, "joint": None if law is None else round(float(law[h]), 2)})
        print("done", kind, "|", tenure, flush=True)
json.dump(out, open(sys.argv[2], "w"))
