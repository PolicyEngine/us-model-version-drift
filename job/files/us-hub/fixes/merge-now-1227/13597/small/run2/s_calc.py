"""s_calc.py <core folder> <tree> <out.json> <plain|pairs|blanks|single|limits|early> <here>: the model's results for the made-up homes.
No home enters a calculated variable, so all homes of a year share a run. pairs: another household stands before each home."""
import collections, json, sys
core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402
import s_homes as K  # noqa: E402
from policyengine_us import Simulation  # noqa: E402

ON_PERSON = ["is_parent_for_medicaid_nfc", "medicaid", "chip"]
ON_UNIT = ["aca_ptc", "medicaid_expects_to_file"]
ON_HOME = ["household_net_income", "household_net_income_including_health_benefits"]
P = K.person


def entries(h, n):
    p, way, rows = h["people"], h["way"], []
    number = lambda i: n * 10 + i + 1
    for i, q in enumerate(p):
        e = {"age": q["age"], "tax_unit_role_input": q["role"], "employment_income": q["wages"], "immigration_status": "CITIZEN" if q["legal"] else "UNDOCUMENTED"}
        count = sum(i in x["parents"] for x in p)
        parents = list(q["parents"])
        if way != "none" and way != "counts":
            e["person_id"] = number(i)
            if way != "ids":
                claims = [j for j in parents if p[j]["unit"] == q["unit"] and p[j]["role"] != "DEPENDENT"] or parents
                own_return = q["role"] != "DEPENDENT"
                parents = [] if own_return and way != "one id, grown children named" else claims[:1]
            for slot, j in enumerate(parents, 1):
                e[f"parent_{slot}_id"] = number(j)
            if way == "same id twice" and parents:
                e["parent_2_id"] = e["parent_1_id"]
        if count and way not in ("none", "ids"):
            e["own_children_in_household"] = count
        e.update(q.get("more", {}))
        if mode == "blanks":
            e = {"parent_1_id": 0, "parent_2_id": 0, "own_children_in_household": 0, "is_separated": False, **e}
        rows.append(e)
    return rows


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes, 1):
        y, tag, p = str(h["year"]), f"h{n - 1}_", h["people"]
        names = [f"{tag}p{i}" for i in range(len(p))]
        for a, e in zip(names, entries(h, n)):
            s["people"][a] = {k: {y: v} for k, v in e.items()}
        whole = {"members": names}
        s["families"][tag], s["spm_units"][tag] = dict(whole), dict(whole)
        s["households"][tag] = {**whole, "state_code": {y: h["state"]}}
        for u in sorted({q["unit"] for q in p}):
            s["tax_units"][f"{tag}t{u}"] = {"members": [a for a, q in zip(names, p) if q["unit"] == u]}
        for i, q in enumerate(p):
            if q["spouse"] is None or q["spouse"] > i:
                s["marital_units"][f"{tag}m{i}"] = {"members": [names[i]] + ([] if q["spouse"] is None else [names[q["spouse"]]])}
    return s


def run(homes, take):
    y, s = homes[0]["year"], situation(homes)
    sim = Simulation(situation=s)
    get = lambda names: {n: np.asarray(sim.calculate(n, y), dtype=float) for n in names}
    person, unit, home = get(ON_PERSON), get(ON_UNIT), get(ON_HOME)
    where = {a: i for i, a in enumerate(s["people"])}; units = {a: i for i, a in enumerate(s["tax_units"])}
    result = []
    for i in take:
        p = homes[i]["people"]
        rows = [where[f"h{i}_p{j}"] for j in range(len(p))]; us = [units[f"h{i}_t{u}"] for u in sorted({q["unit"] for q in p})]
        result.append({**{n: [round(float(v[q]), 2) for q in rows] for n, v in person.items()}, **{n: [round(float(v[q]), 2) for q in us] for n, v in unit.items()}, **{n: round(float(v[i]), 2) for n, v in home.items()}})
    return result


def neighbour(h, n):
    a = [P(58, 0, pay=0.3), P(12, 0, "DEPENDENT", 0, [0], legal=False), P(33, 1, pay=0.2, parents=[0]), P(8, 1, "DEPENDENT", 0, [2]), P(24, 2, pay=1.2, parents=[0])]
    b = [P(39, 0, pay=0.3), P(13, 0, "DEPENDENT", 0, [0], legal=False), P(38, 1, pay=0.1), P(10, 1, "DEPENDENT", 0, [2, 0])]
    p = (a, b)[n % 2]
    return dict(id=-1, year=h["year"], state=h["state"], way=("one id", "same id twice", "counts")[n % 3], people=K.dollars(p, h["state"], h["year"]))


def limit_homes():
    X = lambda age=13, **m: {**P(age, 0, "DEPENDENT", 0, [0], legal=False), "more": m}
    Y = lambda age=10, ps=(2,): P(age, 1, "DEPENDENT", 0, ps)
    def home(name, people, wages, way="one id", state="MT", year=2026, counts=None):
        q = [{**x, "wages": w, "more": dict(x.get("more", {}))} for x, w in zip(people, wages)]
        for i, c in (counts or {}).items():
            q[i]["more"]["own_children_in_household"] = c
        return name, dict(id=name, year=year, state=state, way=way, people=q)
    A, B = lambda age=40: P(age, 0), lambda age=38, **k: P(age, 1, **k)
    out = [
        home("mother 55, daughter 32 with a child, count 2", [A(55), X(12), B(32), Y()], (5985, 0, 2170, 0), counts={0: 2, 2: 1}),
        home("parent 40, own child of 22 on a return without ids, count 2", [A(), X(), B(), Y(), P(22, 2)], (5985, 0, 2170, 0, 20000), counts={0: 2, 2: 1}),
        home("control: parents of 40 and 38, count 2", [A(), X(), B(), Y()], (5985, 0, 2170, 0), counts={0: 2, 2: 1}),
        home("control with count 1 (sisters)", [A(), X(), B(), Y()], (5985, 0, 2170, 0), counts={0: 1, 2: 1}),
        home("parent 43, child 13 with both ids 9, count 1", [A(43), X(13, parent_1_id=9, parent_2_id=9), B(40), Y()], (5985, 0, 2170, 0), counts={0: 1, 2: 1}),
        home("the same with one id 9", [A(43), X(13, parent_1_id=9), B(40), Y()], (5985, 0, 2170, 0), counts={0: 1, 2: 1}),
        home("known limit: a second child without coverage on the other return", [A(), X(), B(), Y(), {**P(7, 1, "DEPENDENT", 0, [2], legal=False)}], (5985, 0, 2170, 0, 0), counts={0: 2, 2: 2}),
        home("the same, the second child also names the parent", [A(), X(), B(), Y(), {**P(7, 1, "DEPENDENT", 0, [2], legal=False), "more": {"parent_2_id": 11}}], (5985, 0, 2170, 0, 0), counts={0: 2, 2: 2}),
        home("couple, one spouse's grown child of 22 without ids, count 2", [P(45, 0, spouse=1), P(41, 0, "SPOUSE", spouse=0), B(), X(), Y(), P(22, 2)], (3200, 0, 1500, 0, 0, 21000), counts={0: 2, 1: 1, 2: 1}),
        home("couple, shared child, count 2", [P(45, 0, spouse=1), P(41, 0, "SPOUSE", spouse=0), B(), X(), Y()], (3200, 0, 1500, 0, 0), counts={0: 2, 1: 1, 2: 1}),
    ]
    for gap in (14, 15, 16):
        out.append(home(f"somebody {gap} years younger than the parent of 40 on their own return", [A(), X(), B(), Y(), P(40 - gap, 2)], (5985, 0, 2170, 0, 20000), counts={0: 2, 2: 1}))
        out.append(home(f"the other adult is {gap} years younger, parent of 40", [A(), X(), B(40 - gap), Y(4)], (5985, 0, 2170, 0), counts={0: 2, 2: 1}))
        out.append(home(f"Hawaii 2016, the other adult is {gap} years younger, parent of 40", [A(), X(9), B(40 - gap), Y(1)], (11937, 0, 4230, 0), state="HI", year=2016, counts={0: 2, 2: 1}))
    for c in (1, 2, 3):
        out.append(home(f"grown child of 22 at home, count {c}", [A(), X(), B(), Y(), P(22, 2)], (5985, 0, 2170, 0, 20000), counts={0: c, 2: 1}))
    for age in (18, 19):
        out.append(home(f"the covered child is {age}", [A(), X(), B(), Y(age)], (5985, 0, 2170, 0), counts={0: 2, 2: 1}))
    for w in (6275.99, 6276, 6276.01):
        out.append(home(f"shared child, parent earns ${w}", [A(), X(), B(), Y()], (w, 0, 2170, 0), counts={0: 2, 2: 1}))
    for w in (20279.99, 20280, 20280.01):
        out.append(home(f"Hawaii 2016, shared child, parent earns ${w}", [A(), X(9), B(), Y(1)], (w, 0, 4230, 0), state="HI", year=2016, counts={0: 2, 2: 1}))
    out.append(home("Hawaii 2016, mother 55 with $18,928, daughter 32, own child of 12", [A(55), X(12), B(32), Y(2)], (18928, 0, 516, 0), state="HI", year=2016, counts={0: 2, 2: 1}))
    out.append(home("Hawaii 2016, shared child, parent of 40 with $18,928", [A(), X(12), B(), Y(2)], (18928, 0, 516, 0), state="HI", year=2016, counts={0: 2, 2: 1}))
    out.append(home("spouse 16 years younger on their own return, shared child, count 2", [P(40, 0, spouse=4), X(), B(), Y(), P(24, 2, spouse=0)], (5985, 0, 2170, 0, 0), counts={0: 2, 2: 1}))
    return [(n, h) for n, h in out]


found = {}
if mode in ("plain", "pairs", "blanks"):
    groups = collections.defaultdict(list)
    for h in K.all_homes():
        if mode != "blanks" or h["way"] in ("one id", "none") and h["home"] % 3 == 0:
            groups[h["year"]].append(h)
    for k in sorted(groups):
        batch, take = groups[k], range(len(groups[k]))
        if mode == "pairs":
            batch = [x for n, h in enumerate(groups[k]) for x in (neighbour(h, n), h)]; take = range(1, len(batch), 2)
        found.update((h["id"], v) for h, v in zip(groups[k], run(batch, take), strict=True))
        print(mode, k, len(groups[k]), flush=True)
elif mode == "single":
    for h in K.all_homes()[::1201]:
        found[h["id"]] = run([h], [0])[0]
elif mode == "limits":
    for name, h in limit_homes():
        found[name] = run([h], [0])[0]
elif mode == "early":
    for year in range(2005, 2016):
        for state in ("MT", "HI", "OH"):
            for name, h in limit_homes()[:10] + limit_homes()[10:19:3]:
                sim = Simulation(situation=situation([{**h, "year": year, "state": state}])); row = {}
                for v in ("is_parent_for_medicaid_nfc", "is_parent_for_medicaid", "is_medicaid_eligible", "medicaid_enrolled", "medicaid"):
                    try:
                        row[v] = [round(float(x), 2) for x in sim.calculate(v, year)]
                    except Exception as error:  # a stop is a result here
                        row[v] = f"STOP {type(error).__name__}"
                found[f"{year} {state} {name}"] = row
json.dump(found, open(out, "w"))
print(mode, len(found), "results", flush=True)
