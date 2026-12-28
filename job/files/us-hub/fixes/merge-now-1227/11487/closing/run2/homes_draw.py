"""1,600 made-up Connecticut homes for 2026 and the lawful State Supplement of each, by a hand rule that never reads the model.

Sources: UPM 4520.15 B and C (personal needs, Level 1 and Level 2 shelter), P-4520.05 steps 3 and 4 (spouses, facilities), UPM 5030.15 B
(disregards), UPM 5520.10 (need less applied income), the standards chart of January 1, 2026, and the SSI rates of 2026.
Property tax, fire insurance and water bills are shelter costs too, but no home here has any.
"""
import random

RATE, COUPLE = 99400, 149100  # SSI in cents a month
NEEDS = {"alone": 19735, "married": 19855}  # 4520.15 B; married means living with the spouse
STANDARD, SPECIAL = 56200, 62990  # 5030.15 B.1.a and c: special with somebody at home who isn't parent, spouse or child
YEAR = "2026"
MONTHS = range(1, 13)


def cost(r):
    """A monthly cost in whole dollars."""
    return 0 if r.random() < 0.04 else r.randint(100, 1500)


def pay_split(r, total):
    first = r.randint(0, total)
    return [first, total - first]


def draw(number, kind):
    """people: role -> age, benefit a month (Social Security), rent and reported mortgage a month, months in care."""
    r = random
    home = {"id": number, "kind": kind, "own": r.random() < 0.5, "mortgage": 0, "entry": False, "joint": False}
    couple = kind.startswith("couple") or kind.startswith("care")
    claimants = ["a", "b"] if couple else ["a"]
    benefit = r.choice([0, 0, 0, r.randint(100, 1400)]) if not couple else r.choice([0, 0, r.randint(50, 900)])
    people = {n: {"age": r.randint(65, 90) if couple or r.random() < 0.7 else r.randint(30, 60), "benefit": benefit, "claims": True} for n in claimants}
    if kind in ("single, child", "couple, child") or kind == "care" and r.random() < 0.15:
        for i in range(r.choice([1, 1, 2])):
            people[f"child{i}"] = {"age": r.randint(1, 16)}
    if kind.endswith("relative") or kind.endswith("roommate"):
        role = "roommate" if kind.endswith("roommate") else r.choice(["grown", "grown", "sibling"])
        people[role] = {"age": r.randint(25, 60), "wages": r.randint(1000, 4000)}
        home["entry"] = role == "roommate" and r.random() < 0.5
    total = cost(r)
    if kind == "care":
        # The other spouse is in a facility that Medicaid mostly pays for, for one stretch of the year.
        length = r.randint(1, 12)
        start = r.randint(1, 13 - length)
        people["b"]["care"] = [m for m in MONTHS if start <= m < start + length]
        if r.random() < 0.5:  # a spouse too young for SSI, without income
            people["b"].update(age=r.randint(40, 60), benefit=0, claims=False)
    others = [n for n in people if n not in claimants]
    helper = [n for n in others if not n.startswith("child")]
    if home["own"]:
        home["mortgage"] = total
        way = r.random()
        if couple and others and kind != "care" and way < 0.3:  # the shares are entered
            for n, x in zip("ab", pay_split(r, total)):
                people[n]["reported"] = x
        elif not couple and way < 0.4:  # the owner's amount is entered
            people["a"]["reported"] = total
        if helper and r.random() < 0.4:  # pays the owner for a room
            people[helper[0]]["rent"] = r.randint(100, 800)
    else:
        if not couple:
            people["a"]["rent"] = total
            if helper and r.random() < (0.5 if "roommate" in people else 0.2):
                people[helper[0]]["rent"] = max(cost(r), 100)
        else:
            way = r.random()
            if way < 0.5 or kind == "care" and way < 0.7:
                people["a"]["rent"] = total  # one rent on one spouse
                if others and kind != "care" and r.random() < 0.3:
                    people["a"]["reported"] = people["b"]["reported"] = 0  # this spouse alone owes it
                elif others and r.random() < 0.15:
                    home["joint"] = True
            else:
                people["a"]["rent"], people["b"]["rent"] = pay_split(r, total)
            if helper and r.random() < 0.4:
                people[helper[0]]["rent"] = r.randint(100, 800)
    home["people"] = people
    return home


def named():
    old = {"age": 70, "benefit": 0, "claims": True}
    young = {"age": 40, "benefit": 0, "claims": True}
    child = {"age": 8}
    stay = list(range(3, 11))
    rows = {
        "A owner alone, $500 mortgage": dict(mortgage=500, people={"a": old}),
        "B owner of 40 with a child of 8, $500 mortgage": dict(mortgage=500, people={"a": young, "child0": child}),
        "D grandparent of 70 with a grandchild of 8, $500 mortgage": dict(mortgage=500, people={"a": old, "child0": child}),
        "E couple and a child, $660 rent on one spouse": dict(people={"a": {**old, "rent": 660}, "b": old, "child0": child}),
        "E1 the same, and that spouse alone owes it": dict(people={"a": {**old, "rent": 660, "reported": 0}, "b": {**old, "reported": 0}, "child0": child}),
        "F couple and a working daughter of 45, $660 rent on one spouse": dict(people={"a": {**old, "rent": 660}, "b": old, "grown": {"age": 45, "wages": 2500}}),
        "G couple alone, $1,000 mortgage": dict(mortgage=1000, people={"a": old, "b": old}),
        "H couple alone, $450 rent each": dict(people={"a": {**old, "rent": 450}, "b": {**old, "rent": 450}}),
        "J renter, $660, spouse of 58 in care March to October": dict(people={"a": {**old, "rent": 660}, "b": {"age": 58, "benefit": 0, "claims": False, "care": stay}}),
        "J1 owner, $660 mortgage, spouse of 58 in care March to October": dict(mortgage=660, people={"a": old, "b": {"age": 58, "benefit": 0, "claims": False, "care": stay}}),
        "J2 renter, $660, spouse of 70 on SSI in care March to October": dict(people={"a": {**old, "rent": 660}, "b": {**old, "care": stay}}),
        "K renter with a working adult child, $380 rent": dict(people={"a": {**old, "rent": 380}, "grown": {"age": 45, "wages": 2500}}),
        "M renter, roommate pays nothing": dict(people={"a": {**old, "rent": 660}, "roommate": {"age": 45, "wages": 2500}}),
        "N two renters, $660 each, entry left out": dict(people={"a": {**old, "rent": 660}, "roommate": {"age": 45, "wages": 2500, "rent": 660}}),
        "O two renters, $660 each, entry made": dict(entry=True, people={"a": {**old, "rent": 660}, "roommate": {"age": 45, "wages": 2500, "rent": 660}}),
        "P owner, $500 mortgage, roommate, entry left out": dict(mortgage=500, people={"a": old, "roommate": {"age": 45, "wages": 2500, "rent": 400}}),
        "Q owner, $500 mortgage, roommate, entry made": dict(mortgage=500, entry=True, people={"a": old, "roommate": {"age": 45, "wages": 2500, "rent": 400}}),
        "R renter with a sibling, $660": dict(people={"a": {**old, "rent": 660}, "sibling": {"age": 60, "wages": 2500}}),
    }
    base = {"kind": "named", "own": False, "mortgage": 0, "entry": False, "joint": False}
    return [{**base, "id": i, "name": n, **v} for i, (n, v) in enumerate(rows.items(), 9000)]


def all_homes():
    random.seed(11487)
    kinds = (["single, alone"] * 250 + ["single, child"] * 250 + ["single, relative"] * 200 + ["single, roommate"] * 200
             + ["couple, alone"] * 250 + ["couple, child"] * 150 + ["couple, relative"] * 75 + ["couple, roommate"] * 75 + ["care"] * 150)
    return [draw(i, k) for i, k in enumerate(kinds)] + named()


def lawful(home):
    """The lawful supplement for the year, in cents, of the claimants who live at home all year."""
    people, total = home["people"], 0
    spouse = "b" in people
    for month in MONTHS:
        away = month in people.get("b", {}).get("care", [])
        together = spouse and not away
        others = [n for n in people if n not in ("a", "b")]
        alone = not others
        costs = {}
        for n in ("a", "b"):
            costs[n] = people.get(n, {}).get("rent", 0) + people.get(n, {}).get("reported", 0)
        reported = any("reported" in people.get(n, {}) for n in ("a", "b"))
        house = 0 if reported else home["mortgage"]
        for n in ("a", "b") if spouse and not people.get("b", {}).get("care") else ("a",):
            person = people[n]
            if not person.get("claims"):
                continue
            if together:
                everything = costs["a"] + costs["b"] + house
                known = reported or (costs["a"] and costs["b"] and not house)
                own = costs[n] if known and not alone and not home["joint"] else everything / 2
                limit = 200
            else:
                own = costs[n] + house
                limit = 400 if alone else 200
            shelter = round(100 * min(own, limit))
            needs = NEEDS["married" if together else "alone"] + shelter
            benefit = person["benefit"] * 100
            if together and people["b"].get("claims"):
                ssi = max(COUPLE - max(2 * benefit - 2000, 0), 0) / 2
            else:
                ssi = max(RATE - max(benefit - 2000, 0), 0)
            special = "roommate" in people or "sibling" in people
            counted = max(benefit + ssi - (SPECIAL if special else STANDARD), 0)
            total += max(needs - counted, 0)
    return total


def situation(homes, defaults=False):
    """defaults=True also stores the default of every blank entry for the year, as the website does."""
    y = YEAR
    people, tax, marital, spm, house = {}, {}, {}, {}, {}
    for home in homes:
        tag, names = f"h{home['id']}", {}
        for role, a in home["people"].items():
            n = names[role] = f"{tag}_{role}"
            p = {"age": {y: a["age"]}, "immigration_status": {y: "CITIZEN"}}
            if a.get("claims") and a["age"] < 65:
                p.update(is_disabled={y: True}, meets_ssi_disability_criteria={y: True})
            if a.get("benefit"):
                p["social_security_retirement" if a["age"] >= 62 else "social_security_disability"] = {y: 12 * a["benefit"]}
            if a.get("wages"):
                p["employment_income"] = {y: 12 * a["wages"]}
            if a.get("rent") or defaults:
                p["rent"] = {y: 12 * a.get("rent", 0)}
            if "reported" in a or defaults:
                p["ct_ssp_monthly_mortgage_obligation"] = {y: a.get("reported", -1)}
            if home["entry"] or defaults:
                p["ct_ssp_lives_with_others"] = {y: home["entry"]}
            if home["joint"] and role == "a" or defaults:
                p["ct_ssp_joint_shelter_obligation"] = {y: home["joint"] and role == "a"}
            if a.get("care"):
                for v in ("ssi_lives_in_medical_treatment_facility", "ssi_medicaid_pays_majority_of_care"):
                    p[v] = {f"{y}-{m:02d}": m in a["care"] for m in MONTHS}
            people[n] = p
        core = [n for role, n in names.items() if role in ("a", "b") or role.startswith("child")]
        related = [n for role, n in names.items() if role in ("grown", "sibling")]
        mate = [n for role, n in names.items() if role == "roommate"]
        tax[f"{tag}_t"] = {"members": core}
        for n in related + mate:
            tax[f"{n}_t"] = {"members": [n]}
        spm[f"{tag}_s"] = {"members": core + related, "mortgage_payments": {y: 12 * home["mortgage"]}}
        for n in mate:
            spm[f"{n}_s"] = {"members": [n]}
        pair = [names[r] for r in ("a", "b") if r in names]
        marital[f"{tag}_m"] = {"members": pair}
        for n in names.values():
            if n not in pair:
                marital[f"{n}_m"] = {"members": [n]}
        house[f"{tag}_h"] = {"members": list(names.values()), "state_code": {y: "CT"}}
    return {"people": people, "tax_units": tax, "marital_units": marital, "spm_units": spm, "households": house}
