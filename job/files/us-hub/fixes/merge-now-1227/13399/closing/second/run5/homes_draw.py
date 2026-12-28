"""1,500 made-up Oklahoma homes with an adult entered as outside the TANF case, a few controls, and the lawful grant of each by hand rules.

The lawful amount never reads the model. Sources: OAC 340:10-3-56(a)(3), 340:10-3-57(e), 340:10-3-33, 340:10-3-2(b), 56 O.S. 230.53, Appendix C-1 Schedule IX.
"""
import random

PAY = {1: 180, 2: 225, 3: 292, 4: 361, 5: 422, 6: 483}
NEED = {1: 398, 2: 499, 3: 645, 4: 798, 5: 933, 6: 1068}
LIMIT = {2022: 1000, 2026: 2250}


def monthly(low, high):
    """A whole number of dollars a month, as a yearly amount."""
    return 12 * random.randint(low, high)


def draw(number, kind):
    r = random
    home = {"id": number, "kind": kind}
    home["parent"] = {"age": r.randint(20, 48), "savings": r.choice([0, 0, r.randint(0, 3000)])}
    if r.random() < 0.45:
        home["parent"].update(pay=monthly(100, 1300), hours=r.choice([15, 25, 32, 40]))
    home["children"] = [{"age": r.randint(0, 16)} for _ in range(r.choice([1, 1, 2, 3]))]
    outside = []
    if kind == "step":
        a = {"age": r.randint(20, 55), "savings": r.choice([0, r.randint(0, 20000)])}
        if r.random() < 0.75:
            a.update(pay=monthly(200, 3500), hours=r.choice([10, 20, 30, 40, 45]))
        if r.random() < 0.12:
            a["pension"] = monthly(100, 1500)
        if r.random() < 0.12:
            a["support_paid"] = monthly(50, 400)
        outside.append(a)
        if r.random() < 0.08:
            home["children"].append({"age": r.randint(1, 16), "ssi": True})
    elif kind in ("grandparent", "grandparents"):
        for _ in range(2 if kind == "grandparents" else 1):
            a = {"age": r.randint(max(home["parent"]["age"] + 18, 45), 88), "savings": r.choice([0, r.randint(0, 20000)])}
            if a["age"] >= 62 and r.random() < 0.7:
                a["social_security"] = monthly(400, 2200)
            elif r.random() < 0.5:
                a.update(pay=monthly(300, 3500), hours=r.choice([20, 40]))
            outside.append(a)
    else:
        a = {"age": r.randint(19, 60), "savings": r.choice([0, r.randint(0, 20000)])}
        if r.random() < 0.75:
            a.update(pay=monthly(200, 3500), hours=r.choice([20, 40]))
        outside.append(a)
    home["outside"] = outside
    if r.random() < 0.10:
        outside[0]["support"] = monthly(50, 400)
    elif r.random() < 0.05:
        home["children"][0]["support"] = monthly(50, 400)
    if r.random() < 1 / 3:
        home["car"] = r.randint(1000, 15000)
        home["owner"] = r.choice(["parent", "outside"])
        home["named"] = r.random() < 0.9
    home["marital_units"] = r.random() < 0.5
    return home


def all_homes():
    random.seed(13399)
    kinds = ["step"] * 500 + ["grandparent"] * 500 + ["aunt"] * 350 + ["grandparents"] * 150
    homes = [draw(i, k) for i, k in enumerate(kinds)]
    base = {"parent": {"age": 32, "savings": 0}, "children": [{"age": 6}], "marital_units": True}
    step, older = {"age": 34, "savings": 0}, {"age": 62, "savings": 0}
    named = {
        "R1 parent's $9,000 car, grandparent outside": dict(kind="grandparent", outside=[older], car=9000, owner="parent", named=True),
        "R1u the same, nobody named as owner": dict(kind="grandparent", outside=[older], car=9000, owner="parent", named=False),
        "R2 stepparent $21,600 at 20 hours": dict(kind="step", outside=[{**step, "pay": 21600, "hours": 20}]),
        "R2 stepparent $21,600 at 40 hours": dict(kind="step", outside=[{**step, "pay": 21600, "hours": 40}]),
        "R2m the same without marital units": dict(kind="step", outside=[{**step, "pay": 21600, "hours": 40}], marital_units=False),
        "R3 grandparent receives $3,600 for the child": dict(kind="grandparent", outside=[{**older, "support": 3600}]),
        "R3s the same, and the grandparent reports SSI": dict(kind="grandparent", outside=[{**older, "support": 3600, "ssi": True}]),
        "S1 stepparent $21,600 and a sibling on SSI": dict(kind="step", children=[{"age": 6}, {"age": 8, "ssi": True}], outside=[{**step, "pay": 21600, "hours": 40}]),
        "K1 jobless grandparent, no car": dict(kind="grandparent", outside=[older]),
        "K2 aunt with $21,600": dict(kind="aunt", outside=[{**step, "pay": 21600, "hours": 40}]),
        "K3 grandparent's own $9,000 car": dict(kind="grandparent", outside=[older], car=9000, owner="outside", named=True),
        "X1 unmarried partner with $21,600; before October 2025 against the entry's text": dict(kind="partner", outside=[{**step, "pay": 21600, "hours": 40}]),
        "X2 aunt with $21,600 on the parent's return without marital units, against the text": dict(kind="aunt", outside=[{**step, "pay": 21600, "hours": 40}], marital_units=False, one_return=True),
    }
    for i, (name, values) in enumerate(named.items(), 9000):
        homes.append({**base, "id": i, "name": name, **values})
    return homes


def situation(homes, year, entries=True):
    """entries=False stores both entries as false for everybody."""
    people, tax, marital, spm, house = {}, {}, {}, {}, {}
    y = str(year)
    for home in homes:
        tag = f"h{home['id']}"
        rows = [("parent", home["parent"])] + [(f"child{i}", c) for i, c in enumerate(home["children"])] + [(f"out{i}", a) for i, a in enumerate(home["outside"])]
        names = []
        for role, a in rows:
            n = f"{tag}_{role}"
            names.append(n)
            p = {"age": {y: a["age"]}, "ok_tanf_adult_outside_case": {y: entries and role.startswith("out")}}
            owns = bool(home.get("named")) and role == ("parent" if home.get("owner") == "parent" else "out0")
            p["ok_tanf_owns_household_vehicle"] = {y: entries and owns}
            for key, variable in (("pay", "employment_income"), ("hours", "weekly_hours_worked"), ("pension", "taxable_pension_income"),
                                  ("social_security", "social_security_retirement"), ("support", "child_support_received"),
                                  ("support_paid", "child_support_expense"), ("savings", "bank_account_assets"), ("ssi", "receives_ssi")):
                if a.get(key):
                    p[variable] = {y: a[key]}
            people[n] = p
        family = [n for n in names if "_out" not in n]
        out = [n for n in names if "_out" in n]
        joint = home["kind"] == "step" or home.get("one_return")
        tax[f"{tag}_t"] = {"members": family + (out if joint else [])}
        if not joint:
            tax[f"{tag}_u"] = {"members": out}
        spm[f"{tag}_s"] = {"members": names}
        house[f"{tag}_h"] = {"members": names, "state_code": {y: "OK"}, "household_vehicles_equity": {y: home.get("car", 0)}}
        if home["marital_units"]:
            couple = [names[0]] + out if home["kind"] == "step" else out if len(out) == 2 else []
            if couple:
                marital[f"{tag}_m"] = {"members": couple}
            for n in names:
                if n not in couple:
                    marital[f"{n}_m"] = {"members": [n]}
    result = {"people": people, "tax_units": tax, "spm_units": spm, "households": house}
    if marital:
        if any(not h["marital_units"] for h in homes):
            raise ValueError("one situation can't mix homes with and without marital units")
        result["marital_units"] = marital
    return result


def lawful(home, year):
    """The lawful grant a month, in cents, and the counted part of the outside adults' income."""
    children = [c for c in home["children"] if not c.get("ssi")]
    n = 1 + len(children)
    first = home["outside"][0]
    # 340:10-3-57(e): the spouse's share. Before September 15, 2025: nothing if a dependent of the couple gets SSI, and an
    # unmarried partner's income counts without the exemption of one half. Since then neither rule exists.
    share, on_ssi = 0, len(home["children"]) - len(children)
    if home["kind"] == "step" and not (year < 2025 and on_ssi) or home["kind"] == "partner" and year < 2025:
        pay = max(first.get("pay", 0) * 100 // 12 - 12000, 0)
        if home["kind"] == "step":
            pay = pay / 2
        share = max(pay + first.get("pension", 0) * 100 / 12 - NEED[1 + on_ssi] * 100 - first.get("support_paid", 0) * 100 / 12, 0)
    support = sum(a.get("support", 0) for a in home["outside"] + children) * 100 / 12
    wages = home["parent"].get("pay", 0) * 100 / 12
    resources = home["parent"]["savings"] + (max(home.get("car", 0) - 5000, 0) if home.get("owner") == "parent" else 0)
    if resources > LIMIT[year]:
        return 0
    if wages + share + support >= NEED[n] * 185:
        return 0
    work = 24000 if home["parent"].get("hours", 0) >= 30 else 12000
    counted = max(wages - work, 0)
    if wages <= 206400:
        counted = counted / 2
    grant = PAY[n] * 100 - counted - share - support
    return grant if grant >= 1000 else 0
