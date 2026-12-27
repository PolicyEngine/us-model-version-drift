"""One version of the model on the made-up households: one.py <tree> <core> <out> <new or main>"""
import gc, json, sys, time

tree, core, out, which = sys.argv[1:5]
sys.path[:0] = [core, tree, "/w/us-hub-count"]
import homes, law
import policyengine_us
from policyengine_us import Simulation

assert policyengine_us.__file__.startswith(tree), policyengine_us.__file__
NAME = dict(line24="pell_grant_head_income_tax_paid", line22="income_tax_before_refundable_credits", taxable="taxable_income", agi="adjusted_gross_income")


def situation(rows, y, option):
    ty = y - 2
    s = {k: {} for k in ("people", "tax_units", "spm_units", "households", "marital_units", "families")}
    both = lambda a, b=None: {ty: a, y: a if b is None else b}
    for i, h in enumerate(rows):
        dep = h["student"] == "dep"
        head = {"age": both(45 if dep else 33, 47 if dep else 35), "is_tax_unit_head": both(True), "employment_income": both(h["w1"], h.get("now")), "taxable_interest_income": both(h["interest"]),
                "qualified_dividend_income": both(h["q"]), "self_employment_income": both(h["se"]), "educator_expense": both(h["ed"]), "student_loan_interest": both(h["sl"]), "early_withdrawal_penalty": both(h["pen"]), "traditional_401k_contributions": both(h["k1"])}
        if h["care"]:
            head["dependent_care_employer_benefits"] = both(h["care"])
        if h.get("mort"):
            head.update(deductible_mortgage_interest=both(h["mort"]), charitable_cash_donations=both(h["char"]))
        people = {"head": head}
        if h["married"]:
            people["spouse"] = {"age": both(44 if dep else 32, 46 if dep else 34), "is_tax_unit_spouse": both(True), "employment_income": both(h["w2"]), "traditional_401k_contributions": both(h["k2"])}
        for j, a in enumerate(h["deps"]):
            people[f"dep{j}"] = {"age": both(a, a + 2), "is_tax_unit_dependent": both(True), "employment_income": both(h["ws"] if dep and j == 0 else 0)}
        who = people["dep0" if dep else "head"]
        who.update(is_full_time_college_student=both(True), cost_of_attending_college={y: 20000})
        if h["stax"]:
            who["pell_grant_dependent_income_tax_paid"] = {y: h["stax"]}
        unit = {"pell_grant_uses_second_preceding_tax_year": {y: True}} if option else {}
        if h["bill"]:
            unit["dependent_care_assistance_qualified_expenses"] = both(h["bill"])
        if h.get("amt"):
            unit["amt_income"] = {ty: h["amt"]}
        if h.get("entry"):
            t = law.tax_return(h, ty, h["filed"])
            for k in h["entry"]:
                if k == "setax":
                    head["self_employment_tax"] = {ty: float(t[k])}
                else:
                    unit[NAME[k]] = {y if k == "line24" else ty: float(t[k])}
        ids = [f"{k}_{i}" for k in people]
        s["people"].update(zip(ids, people.values()))
        s["tax_units"][f"t{i}"] = {"members": ids, **unit}
        s["spm_units"][f"s{i}"] = {"members": ids, **({"broadband_cost": {y: h["broadband"]}} if h.get("broadband") else {})}
        s["families"][f"f{i}"] = {"members": ids}
        s["households"][f"h{i}"] = {"members": ids, "state_code": both(h["state"]), **({"is_on_tribal_land": {y: True}} if h.get("tribal") else {})}
        first = ids[: 1 + h["married"]]
        s["marital_units"][f"m{i}"] = {"members": first}
        for one in ids[len(first):]:
            s["marital_units"]["m" + one] = {"members": [one]}
    return s


R = {}
hexes = lambda v: [float(a).hex() for a in v]
for name, (y, option, rows) in homes.groups().items():
    t = time.time()
    if which == "release" and (not option or name == "broadband"):
        continue
    kinds = {}  # one simulation for each kind of entry: an input entered for one home is zero, not calculated, for the others beside it
    for i, h in enumerate(rows):
        kinds.setdefault((tuple(h.get("entry") or ()), bool(h.get("amt"))), []).append(i)
    R[name] = {}
    for places in kinds.values():
        some = [rows[i] for i in places]
        sim = Simulation(situation=situation(some, y, option and which != "release"))
        ids, n = [], 0
        for h in some:
            ids.append(n + (1 + h["married"] if h["student"] == "dep" else 0))
            n += 1 + h["married"] + len(h["deps"])
        get = lambda v, p=y: sim.calculate(v, p).tolist()
        p, s = get("pell_grant"), get("pell_grant_sai")
        found = dict(award=hexes(p[i] for i in ids), sai=hexes(s[i] for i in ids), tax=hexes(get("pell_grant_head_income_tax_paid")), agi=hexes(get("adjusted_gross_income", y - 2)), taxable=hexes(get("taxable_income", y - 2)))
        if name.startswith(("broadband", "named 2024")):
            found.update(acp=hexes(get("acp")), net=hexes(get("household_net_income")))
        if which == "new":
            found["whole"] = [bool(v) for v in get("pell_grant_worksheet_in_whole_dollars")]
        for k, v in found.items():
            column = R[name].setdefault(k, [None] * len(rows))
            for i, a in zip(places, v, strict=True):
                column[i] = a
        del sim
        gc.collect()
    print(which, name, len(rows), round(time.time() - t), "s", flush=True)
for y in ():
    s = {k: {} for k in ("people", "tax_units", "spm_units", "households", "marital_units", "families")}
    for i, f in enumerate(homes.filers(y)):
        people = {f"a{i}": {"is_tax_unit_head": {y: True}, **{k: {y: v} for k, v in f["head"].items()}}}
        if f["spouse"]:
            people[f"b{i}"] = {"is_tax_unit_spouse": {y: True}, **{k: {y: v} for k, v in f["spouse"].items()}}
        s["people"].update(people)
        ids = list(people)
        for kind in ("spm_units", "families", "marital_units"):
            s[kind][f"{kind}{i}"] = {"members": ids}
        s["tax_units"][f"t{i}"] = {"members": ids, **{k: {y: v} for k, v in f["tax"].items()}}
        s["households"][f"h{i}"] = {"members": ids, "state_code": {y: f["state"]}}
    sim = Simulation(situation=s)
    R[f"filers {y}"] = dict(amt=hexes(sim.calculate("alternative_minimum_tax", y).tolist()), tax=hexes(sim.calculate("income_tax", y).tolist()))
    del sim
    gc.collect()
    print(which, "filers", y, flush=True)
json.dump(R, open(out, "w"))
