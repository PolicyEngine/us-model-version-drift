"""One version of the model: worker.py <tree> <core folder> <label> <out.json> <folder with homes.py>. Each simulation holds only homes that enter the same calculated variables."""
import json, sys, time
sys.dont_write_bytecode = True
TREE, CORE, LABEL, OUT, HERE = sys.argv[1:6]
sys.path[:0] = [CORE, TREE, HERE]
import homes as H
import policyengine_us
assert policyengine_us.__file__.startswith(TREE), policyengine_us.__file__
start = time.time(); result = {}
SCHOOL = {"young", "unnamed", "yearly", "birthdays", "blank", "uneven", "uneven_ages", "limits", "once", "no_year"}      # everybody in these runs has the school entry
MONTHLY_PAY = H.home(2026, "", "", 45, [2500] * 12, spouse=[14000] * 2 + [3200] * 10, how="month")
YEARLY_PAY = H.home(2026, "", "", 35, 30000, spouse=60000, how="year")
AGES = H.home(2026, "", "", 18, 95000, True, parents=[21600], ages=H.turning(18, 2))
PLAIN = H.home(2026, "", "", 40, 30000, spouse=60000, kids=1)
ZERO_YEAR = H.home(2026, "", "", 40, 30000, spouse=0, how="year")      # a zero entered for the year
ZERO_YEAR["worker"]["pay"] = 0


def situation(homes, year, neighbors=None, school=False):
    s = {k: {} for k in ("people", "tax_units", "families", "spm_units", "marital_units", "households")}
    def put(name, h):
        def pay(row, p, only_ssi=False):
            v = p["pay"]
            if isinstance(v, list):
                row["employment_income"] = {year: p.get("wages", round(sum(v), 2))}
                row["ssi_earned_income"] = {f"{year}-{i:02}": round(x) if p.get("rounded") else x for i, x in enumerate(v, 1) if i > p.get("blank", 0)}
            else:
                if not only_ssi: row["employment_income"] = {year: v}
                if h["how"] == "year" or h["how"] == "zero" and p is h["spouse"]: row["ssi_earned_income"] = {year: v}
        people, w = [], h["worker"]
        row = {"age": {year: w["age"]}, "meets_ssi_disability_criteria": {year: True}}; pay(row, w)
        if w.get("ssdi"): row["social_security_disability"] = {year: w["ssdi"]}
        if w.get("pension"): row["taxable_private_pension_income"] = {year: w["pension"]}
        if w.get("once"): row["monthly_age"] = {year: w["age"]}
        if w.get("no_year"): del row["age"]
        if w.get("ages"): row["monthly_age"] = {f"{year}-{i:02}": a for i, a in enumerate(w["ages"], 1)}
        if h["parents"]: row["is_tax_unit_dependent"] = {year: True}
        people.append((name + "_worker", row, w["student"])); couples = []
        if h["spouse"]:
            row = {"age": {year: h["spouse"]["age"]}}; pay(row, h["spouse"], h["how"] == "year"); people.append((name + "_spouse", row, False)); couples.append([name + "_worker", name + "_spouse"])
        for i, p in enumerate(h["parents"]):
            row = {"age": {year: p["age"]}}; pay(row, p, h["how"] == "year"); people.append((f"{name}_parent{i}", row, False))
            if h["how"] != "unnamed": row["own_children_in_household"] = {year: 1 + h["siblings"]}
        if len(h["parents"]) == 2: couples.append([f"{name}_parent0", f"{name}_parent1"])
        for i in range(h["kids"] + h["siblings"]): people.append((f"{name}_kid{i}", {"age": {year: 6 + 4 * i}, "is_tax_unit_dependent": {year: True}}, False))
        for key, row, student in people:
            if school: row["is_full_time_student"] = {year: student}
            s["people"][key] = row
        everybody = [k for k, _, _ in people]; s["tax_units"][name] = {"members": list(everybody)}
        if h["grandparent"]: s["people"][name + "_grandparent"] = {"age": {year: 71}}; everybody.append(name + "_grandparent"); s["tax_units"][name + "_g"] = {"members": [name + "_grandparent"]}
        for u in ("families", "spm_units"): s[u][name] = {"members": everybody}
        s["households"][name] = {"members": everybody, "state_code": {year: "CA"}}
        joined = {k for c in couples for k in c}
        for i, c in enumerate(couples): s["marital_units"][f"{name}_m{i}"] = {"members": c}
        for k in everybody:
            if k not in joined: s["marital_units"][k + "_m"] = {"members": [k]}
    for i, h in enumerate(homes):
        if neighbors: put(f"n{i}", neighbors[i % len(neighbors)])
        put(f"h{i}", h)
    return s


def run(homes, year, neighbors=None, school=False, net=False):
    s = situation(homes, year, neighbors, school); sim = policyengine_us.Simulation(situation=s); people, houses = list(s["people"]), list(s["households"])
    v = sim.calculate("ca_wdp_eligible", year); at = {k: i for i, k in enumerate(people)}; out = {"yes": [bool(v[at[f"h{i}_worker"]]) for i in range(len(homes))]}
    if net:
        n = sim.calculate("household_net_income", year); at = {k: i for i, k in enumerate(houses)}; out["net"] = [round(float(n[at[f"h{i}"]]), 2) for i in range(len(homes))]
    return out


SETS = {"adults": (H.adults, [MONTHLY_PAY, AGES, PLAIN]), "young": (H.young, [MONTHLY_PAY, AGES, PLAIN]), "unnamed": (H.unnamed, [MONTHLY_PAY, AGES, PLAIN]), "yearly": (H.yearly, [MONTHLY_PAY]), "monthly": (H.monthly, [YEARLY_PAY]),
        "birthdays": (H.birthdays, [AGES, PLAIN, MONTHLY_PAY]), "blank": (H.blank, [AGES])}
for y in (2025, 2026):
    for name, (make, neighbors) in SETS.items():
        t = time.time(); homes = make(y); school = name in SCHOOL; key = f"{y} {name}"
        result[key] = run(homes, y, school=school, net=True); result[key + " beside"] = run(homes, y, neighbors, school)
        pick = homes[::max(1, len(homes) // 6)][:6]; result[key + " alone"] = [run([h], y, school=school)["yes"][0] for h in pick]
        print(LABEL, key, len(homes), sum(result[key]["yes"]), "yes", f"{time.time() - t:.0f} s", flush=True)
    result[f"{y} adults beside a yearly entry"] = run(H.adults(y), y, [YEARLY_PAY])
NEW = {"uneven": H.uneven, "uneven_ages": H.uneven_ages, "limits": H.limits, "zero": H.zero, "once": H.once, "no_year": H.no_year, "partial": H.partial, "rounded": H.rounded}
for y in (2025, 2026):
    for name, make in NEW.items():      # each home in a calculation of its own, then all of them together, beside a family with a yearly entry and beside a yearly zero
        t = time.time(); homes = make(y); school = name in SCHOOL; key = f"{y} {name}"
        result[key] = run(homes, y, school=school, net=True); result[key]["together"] = result[key]["yes"]
        result[key]["yes"] = [run([h], y, school=school)["yes"][0] for h in homes]
        result[key + " beside"] = run(homes, y, [YEARLY_PAY], school); result[key + " beside zero"] = run(homes, y, [ZERO_YEAR], school)
        print(LABEL, key, len(homes), sum(result[key]["yes"]), "yes", f"{time.time() - t:.0f} s", flush=True)
json.dump(result, open(OUT, "w")); print(LABEL, "done", f"{time.time() - start:.0f} s", flush=True)
