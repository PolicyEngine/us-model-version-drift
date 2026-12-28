"""Made-up homes for the exemption rules of Nebraska, Indiana and Massachusetts: what is entered, and the lawful amount by a hand rule. Nothing here reads the model."""
import math
import random

R = random.Random(20261228_10134)
CREDIT = {2015: 142, 2016: 142, 2017: 142, 2018: 142, 2021: 142, 2023: 157, 2024: 166, 2025: 171, 2026: 176}  # through 2020 the model carries 2021's amount back; the count is what is tested
STANDARD = {2025: {"single": 15750, "head": 23625, "joint": 31500}, 2026: {"single": 16100, "head": 24150, "joint": 32200}}
CLAIMED, EXCEPTION, WAGE, PENSION = "claimed_as_dependent_on_another_return", "dependent_claimant_filing_exception", "employment_income", "taxable_private_pension_income"
OUTPUT = {"NE": "ne_exemptions", "IN": "in_base_exemptions", "MA": "ma_income_tax_exemption_threshold"}


def person(role, age, **more):
    return {"age": age, "is_tax_unit_head": role == "head", "is_tax_unit_spouse": role == "spouse", "is_tax_unit_dependent": role == "dependent", **more}


def role(p):
    return next((r for r in ("head", "spouse", "dependent") if p.get(f"is_tax_unit_{r}")), None)


def takes_credit(h):
    """From 2018, for wages and pensions only: does the return take any child or dependent credit?"""
    filers = [p for p in h["people"] if role(p) != "dependent"]
    deps = [p for p in h["people"] if role(p) == "dependent" and p.get("has_tin", True)]
    if any(p.get(CLAIMED) and not p.get(EXCEPTION) for p in filers) or not deps:
        return []
    joint = h["status"] == "joint"
    income = sum(p.get(WAGE, 0) + p.get(PENSION, 0) for p in filers)
    wages = sum(p.get(WAGE, 0) for p in filers)
    kids = [p for p in deps if p["age"] < 17]
    child = {2018: 2000, 2021: 2000, 2023: 2000, 2024: 2000}.get(h["year"], 2200)
    left = child * len(kids) + 500 * (len(deps) - len(kids)) - 50 * max(0, math.ceil((income - (400000 if joint else 200000)) / 1000))
    if h["used_up"] and not kids:
        return []
    standard = STANDARD.get(h["year"], {"single": 12000, "head": 18000, "joint": 24000})
    usable = income > standard["joint" if joint else "head"] or (kids and wages > 2500)
    return deps if left > 0 and usable else []


def law(h):
    """The lawful amount: Neb. Rev. Stat. 77-2716.01(1), Indiana Bulletin 117 page 2, M.G.L. c. 62 s. 5(a), 26 U.S.C. 152(b)(1)."""
    filers = [p for p in h["people"] if role(p) != "dependent"]
    deps = [p for p in h["people"] if role(p) == "dependent"]
    barred = any(p.get(CLAIMED) and not p.get(EXCEPTION) for p in filers)
    own = [p for p in filers if not (h["status"] == "separate" and role(p) == "spouse")]
    if h["state"] == "NE" and h["year"] < 2018:  # the exemptions on the federal return
        return CREDIT[h["year"]] * (sum(not p.get(CLAIMED) for p in filers) + (0 if barred else len(deps)))
    if h["state"] == "NE":
        return CREDIT[h["year"]] * (sum(not (p.get(CLAIMED) and p.get("has_tin", True)) for p in own) + len(takes_credit(h)))
    if h["state"] == "IN":
        return 1000 * (len(filers) + (0 if barred else len(deps)))
    if h["state"] == "MA":
        return {"single": 8000, "head": 14400, "joint": 16400}[h["status"]] + (0 if barred or h["status"] == "single" else 1000 * len(deps))
    return None


def home(kind, note, state, year, people, status=None, used_up=False, group="random", **more):
    filers = sum(role(p) != "dependent" for p in people)
    status = status or ("joint" if filers == 2 else "head" if len(people) > 1 else "single")
    h = dict(kind=kind, note=note, state=state, year=year, people=people, status=status, used_up=used_up, group=group, **more)
    h["law"] = law(h)
    return h


def wages(high=0.04):
    return R.choices((R.randrange(0, 25) * 1000 + R.randrange(1000), R.randrange(25, 110) * 1000 + R.randrange(1000), R.randrange(110, 200) * 1000, R.randrange(200, 600) * 1000), (22, 58, 20 - high * 100, high * 100))[0]


def random_home(state, year):
    kind = R.choices(("single adult", "couple without children", "retired couple", "one parent, children under 17", "couple, children under 17", "child of 17 or 18", "student of 19 to 23 as a dependent", "grandparent as a dependent", "claimable student or worker", "claimable parent", "couple with one claimable spouse"),
                     (12, 8, 5, 17, 25, 7, 6, 4, 9, 5, 2))[0]
    kid = lambda: person("dependent", R.randrange(0, 17))
    head = lambda low=24, top=60, **m: person("head", R.randrange(low, top), **{WAGE: wages(), **m})
    spouse = lambda **m: person("spouse", R.randrange(24, 60), **{WAGE: R.choice((0, wages(0))), **m})
    if kind == "single adult":
        people = [head()]
    elif kind == "couple without children":
        people = [head(), spouse()]
    elif kind == "retired couple":
        people = [person("head", R.randrange(66, 85), **{PENSION: R.randrange(5, 70) * 1000}), person("spouse", R.randrange(66, 85))]
    elif kind == "one parent, children under 17":
        people = [head(), *[kid() for _ in range(R.choice((1, 1, 2, 3)))]]
    elif kind == "couple, children under 17":
        people = [head(), spouse(), *[kid() for _ in range(R.choice((1, 2, 2, 3)))]]
    elif kind == "child of 17 or 18":
        people = [head(36), *([spouse()] if R.random() < 0.6 else []), person("dependent", R.choice((17, 18)), is_full_time_student=True), *([kid()] if R.random() < 0.4 else [])]
    elif kind == "student of 19 to 23 as a dependent":
        people = [head(40), *([spouse()] if R.random() < 0.6 else []), person("dependent", R.randrange(19, 24), is_full_time_student=True)]
    elif kind == "grandparent as a dependent":
        people = [head(35), person("dependent", R.randrange(66, 90))]
    elif kind == "claimable student or worker":
        people = [person("head", R.randrange(17, 24), **{WAGE: R.randrange(1, 32) * 1000, "is_full_time_student": True, CLAIMED: True})]
    elif kind == "claimable parent":
        people = [person("head", R.randrange(17, 24), **{WAGE: R.randrange(5, 30) * 1000, "is_full_time_student": True, CLAIMED: True, EXCEPTION: R.random() < 0.2}), person("dependent", R.randrange(0, 4)), *([person("dependent", R.randrange(0, 4))] if R.random() < 0.3 else [])]
    else:
        people = [person("head", R.randrange(19, 24), **{WAGE: R.randrange(10, 60) * 1000}), person("spouse", R.randrange(19, 24), **{CLAIMED: True, "is_full_time_student": True}), *([kid()] if R.random() < 0.5 else [])]
    return home(kind, "", state, year, people)


def named():
    P, S, D = "head", "spouse", "dependent"
    out = []
    add = lambda note, state, year, people, **m: out.append(home("named", note, state, year, people, group="named", **m))
    for year in (2025, 2026):
        add("parent, child of 8, $40,000", "NE", year, [person(P, 35, **{WAGE: 40000}), person(D, 8)])
        add("couple, 8 and 17, $80,000", "NE", year, [person(P, 40, **{WAGE: 80000}), person(S, 38), person(D, 8), person(D, 17)])
        add("parent, mother of 70, $50,000", "NE", year, [person(P, 40, **{WAGE: 50000}), person(D, 70)])
        add("student of 20, claimed", "NE", year, [person(P, 20, **{WAGE: 20000, CLAIMED: True})])
        add("student of 20, blank", "NE", year, [person(P, 20, **{WAGE: 20000})])
        add("student of 20, claimed, no number", "NE", year, [person(P, 20, **{WAGE: 20000, CLAIMED: True, "has_tin": False, "ssn_card_type": "NONE"})])
        add("couple, one spouse claimed, child", "NE", year, [person(P, 23, **{WAGE: 60000}), person(S, 21, **{CLAIMED: True}), person(D, 2)])
        add("couple, dependent of 17 without a number", "NE", year, [person(P, 40, **{WAGE: 80000}), person(S, 38), person(D, 17, has_tin=False, ssn_card_type="NONE")])
        add("separate return listing the spouse", "NE", year, [person(P, 40, **{WAGE: 50000}), person(S, 38)], status="separate")
        for wage in (243000, 243001, 209000, 209001):
            add(f"parent, child of {8 if wage > 210000 else 17}, ${wage:,}", "NE", year, [person(P, 40, **{WAGE: wage}), person(D, 8 if wage > 210000 else 17)])
        for wage in (487000, 487001, 409000, 409001):
            add(f"couple, {'two children' if wage > 410000 else 'child of 17'}, ${wage:,}", "NE", year, [person(P, 40, **{WAGE: wage}), person(S, 38), *([person(D, 8), person(D, 10)] if wage > 410000 else [person(D, 17)])])
        for wage in (2499.99, 2500, 2500.01, 2501, 242999.99, 243000.02):
            add(f"parent, child of 8, ${wage:,}", "NE", year, [person(P, 30, **{WAGE: wage}), person(D, 8)])
        for wage in (208999.98, 209000.02):
            add(f"parent, child of 17, ${wage:,}", "NE", year, [person(P, 40, **{WAGE: wage}), person(D, 17)])
        for age in (16, 17):  # without federal tax only a child under 17 brings a credit that is taken
            add(f"parent, child of {age}, $20,000", "NE", year, [person(P, 40, **{WAGE: 20000}), person(D, age)])
        add("couple, two children, $500,000", "NE", year, [person(P, 40, **{WAGE: 500000}), person(S, 38), person(D, 8), person(D, 10)])
        add("parent, child of 8, $300,000", "NE", year, [person(P, 35, **{WAGE: 300000}), person(D, 8)])
        add("claimed parent of two with the filing exception, $22,000", "NE", year, [person(P, 21, **{WAGE: 22000, CLAIMED: True, EXCEPTION: True, "is_full_time_student": True}), person(D, 1), person(D, 3)])
        add("mother of 19, claimed, baby, $20,000", "IN", year, [person(P, 19, **{WAGE: 20000, CLAIMED: True}), person(D, 1)])
        add("mother of 19, claimed, baby, $20,000, filing exception", "IN", year, [person(P, 19, **{WAGE: 20000, CLAIMED: True, EXCEPTION: True}), person(D, 1)])
        add("mother of 19, claimed, baby, $15,000", "MA", year, [person(P, 19, **{WAGE: 15000, CLAIMED: True}), person(D, 1)])
    for year in (2015, 2016, 2017, 2018):
        add("couple, dependent of 17, $80,000", "NE", year, [person(P, 45, **{WAGE: 80000}), person(S, 43), person(D, 17)])
        add("couple, child of 8, $150,000", "NE", year, [person(P, 45, **{WAGE: 150000}), person(S, 43), person(D, 8)])
        add("parent, child of 8, $90,000", "NE", year, [person(P, 45, **{WAGE: 90000}), person(D, 8)])
        add("single adult", "NE", year, [person(P, 45, **{WAGE: 60000})])
        add("student of 20, claimed", "NE", year, [person(P, 20, **{WAGE: 20000, CLAIMED: True})])
        add("claimed parent, child", "NE", year, [person(P, 21, **{WAGE: 20000, CLAIMED: True}), person(D, 2)])
    return out


def all_homes():
    homes = [random_home(state, year) for state, n in (("NE", 250), ("IN", 70), ("MA", 70), ("KS", 20), ("IA", 20)) for year in (2025, 2026) for _ in range(n)]
    homes += named()
    for i, h in enumerate(homes):
        h["id"] = i
    return homes


def neighbour(state, year, i=0):
    """An unrelated home that stands before another one."""
    P, S, D = "head", "spouse", "dependent"
    people = [[person(P, 45, **{WAGE: 30000})], [person(P, 20, **{WAGE: 15000, CLAIMED: True})], [person(P, 40, **{WAGE: 500000}), person(S, 40), person(D, 5)], [person(P, 21, **{WAGE: 12000, CLAIMED: True}), person(D, 1)]][i % 4]
    return home("neighbour", "", state, year, people)


if __name__ == "__main__":
    import collections

    homes = all_homes()
    print(len(homes), collections.Counter((h["state"], h["group"]) for h in homes))
    print(collections.Counter(h["kind"] for h in homes))
    for h in homes:
        if h["group"] == "named" and h["year"] in (2017, 2018, 2025):
            print(h["year"], h["state"], h["note"], h["law"])
