"""Made-up homes for Connecticut's State Supplement and the amounts by law, worked out by hand. Nothing here imports the model.

The rule is the state's manual: 4520.15 (needs, shelter), P-4520.05 step 3 (spouses), 5030.15 B (what comes off the income) and the
federal SSI rates. A home holds the facts (who lives there, who owes what); entries() says what a user would enter for it.
Months are 1 to 12. Money is a month's amount in dollars.
"""
import random

YEARS = (2025, 2026)
HISTORY = tuple(range(2015, 2023))
SSI = {2015: (733, 1100), 2016: (733, 1100), 2017: (735, 1103), 2018: (750, 1125), 2019: (771, 1157), 2020: (783, 1175),
       2021: (794, 1191), 2022: (841, 1261), 2023: (914, 1371), 2024: (943, 1415), 2025: (967, 1450), 2026: (994, 1491)}

# What comes off the income: 5030.15 B.1.a, $227 of 2007 raised each January; the numbers stand in state plan amendments, hearing decisions and charts
OFF = {2015: 337.0, 2016: 337.0, 2017: 339.0, 2018: 339.0, 2019: 339.0, 2020: 351.0, 2021: 362.0, 2022: 409.0, 2023: 482.0, 2024: 511.0, 2025: 535.0, 2026: 562.0}


def amounts(year, month, which):
    """(needs alone, needs of a spouse at home, off the income, the same with somebody unrelated at home). which: 'law' or 'main' (the model's stored amounts)."""
    when = year * 100 + month
    if which == "law":
        # State plan CT-14-034 and CT-20-0003; from July 2021 worked out from the boarding home amount of 2021 (30.36 / 29.95)
        needs = (170.06, 171.10) if when < 202107 else (172.39, 173.44) if when < 202207 else (180.55, 181.65) if when < 202510 else (197.35, 198.55)
        off = OFF[year]
    else:
        needs = (164.0, 181.65) if when < 202207 else (180.55, 181.65) if when < 202510 else (197.35, 198.55)
        off = 278.0 if when < 202207 else 409.0 if when < 202510 else 535.0 if when < 202601 else 562.0
    return (*needs, off, round(off + 67.90, 2))


def person(age, ss=0.0, wages=0.0, care=(), rent=0.0, disabled=False, kin="self", boards=False):
    return dict(age=age, ss=float(ss), wages=float(wages), care=tuple(sorted(care)), rent=float(rent), disabled=disabled, kin=kin, boards=boards)


def home(year, kind, first, spouse=None, others=(), mortgage=0.0, owner="joint", mode="year", rent_joint=False, unrelated_entered=True, known=False, one_unit=True, note=""):
    """owner: who owes the mortgage, 'first', 'spouse' or 'joint'. mode: the mortgage is entered for the year or as each one's month.
    known: a monthly mortgage of 0 says that the shares of the rent are known. one_unit: the third person is in the couple's SPM unit."""
    return dict(year=year, kind=kind, first=first, spouse=spouse, others=list(others), mortgage=float(mortgage), owner=owner, mode=mode,
                rent_joint=rent_joint, unrelated_entered=unrelated_entered, known=known, one_unit=one_unit, note=note)


members = lambda h: [h["first"], *([h["spouse"]] if h["spouse"] else []), *h["others"]]
aged = lambda p: p["age"] >= 65 or p["disabled"]
there = lambda p, m: m not in p["care"] and not p["boards"]


def ssi(h, m):
    """SSI of the first person and the spouse in the month: the couple's rate, or each one's own when one of them is in care."""
    single, couple = SSI[h["year"]]
    a, b = h["first"], h["spouse"]
    def own(p, rate):
        if not aged(p): return 0.0
        rest = max(20 - p["ss"], 0)
        return max(rate - max(p["ss"] - 20, 0) - max(p["wages"] - 65 - rest, 0) / 2, 0)
    if b and aged(a) and aged(b) and (m in a["care"]) == (m in b["care"]):
        if m in a["care"]: return [own(a, 30), own(b, 30)]
        s, w = a["ss"] + b["ss"], a["wages"] + b["wages"]
        total = max(couple - max(s - 20, 0) - max(w - 65 - max(20 - s, 0), 0) / 2, 0)
        return [total / 2, total / 2]
    return [own(p, 30 if m in p["care"] else single) for p in ([a, b] if b else [a])]


def owes(h, who, m):
    """What this person has to pay in the month: (known to be their own, owed together with the spouse)."""
    a, b = h["first"], h["spouse"]
    p = a if who == 0 else b
    own, joint = p["rent"], 0.0
    if h["rent_joint"]: own, joint = 0.0, a["rent"] + (b["rent"] if b else 0)
    if not b: own += h["mortgage"]
    elif h["owner"] == "joint": joint += h["mortgage"]
    elif (h["owner"] == "first") == (who == 0): own += h["mortgage"]
    return own, joint


def shelter(h, who, m):
    a, b = h["first"], h["spouse"]
    pair = [a, b] if b else [a]
    others = [p for p in h["others"] if there(p, m)]
    own, joint = owes(h, who, m)
    if b and there(pair[1 - who], m):
        if not others:  # solely by themselves: equal halves of all that the two owe
            total = own + joint + owes(h, 1 - who, m)[0]
            return min(total / 2, 200)
        return min(own + joint / 2, 200)
    return min(own + joint, 200 if others else 400)


def law_person(h, who, m, which="law"):
    pair = [h["first"], h["spouse"]] if h["spouse"] else [h["first"]]
    p = pair[who]
    if not aged(p): return 0.0
    alone, married, off, off_shared = amounts(h["year"], m, which)
    s = ssi(h, m)[who]
    if s <= 0 and p["ss"] <= 0 and p["wages"] <= 0: return 0.0
    if p["ss"] + p["wages"] + s > 3 * SSI[h["year"]][0]: return 0.0
    if m in p["care"]: return max(75 - p["ss"] - s - p["wages"], 0)
    with_spouse = len(pair) == 2 and there(pair[1 - who], m)
    unrelated = any(there(q, m) and q["kin"] == "other" for q in h["others"])
    need = (married if with_spouse else alone) + shelter(h, who, m)
    earned = max(p["wages"] - 65, 0) / 2
    return max(need - max(p["ss"] + s - (off_shared if unrelated else off), 0) - earned, 0)


def third(p, h, m):
    """A third person who is aged or disabled and has no income: $75 less $30 of SSI in care. At home not worked out: such homes compare the couple only."""
    return 45.0 if aged(p) and m in p["care"] else 0.0


def law(h, which="law"):
    """The year's amount of the couple (or single person)."""
    n = 2 if h["spouse"] else 1
    return round(sum(law_person(h, w, m, which) for w in range(n) for m in range(1, 13)), 2)


def by_month(h, which="law"):
    n = 2 if h["spouse"] else 1
    return [round(sum(law_person(h, w, m, which) for w in range(n)), 4) for m in range(1, 13)]


def entries(h):
    """[(name, {variable: yearly value}, {variable: [12 values]})] for each person, and the units. The first one or two are the couple."""
    out = []
    pair = 2 if h["spouse"] else 1
    a, b = h["first"], h["spouse"]
    for i, p in enumerate(members(h)):
        y, mm = {"age": p["age"], "immigration_status": "CITIZEN"}, {}
        if p["rent"]: y["rent"] = round(p["rent"] * 12, 2)
        if p["ss"]: y["social_security_retirement" if p["age"] >= 62 else "social_security_disability"] = round(p["ss"] * 12, 2)
        if p["wages"]: y["employment_income"] = round(p["wages"] * 12, 2)
        if p["disabled"]: y.update(is_disabled=True, meets_ssi_disability_criteria=True)
        if p["care"]:
            stay = [m in p["care"] for m in range(1, 13)]
            mm.update(ssi_lives_in_medical_treatment_facility=stay, ssi_medicaid_pays_majority_of_care=stay)
        if p["boards"]: mm["ct_ssp_resides_in_boarding_home"] = [True] * 12
        if i < pair:
            if h["mode"] == "month" and h["mortgage"]:
                share = {"joint": h["mortgage"] / pair, "first": h["mortgage"] if i == 0 else 0, "spouse": h["mortgage"] if i == 1 else 0}[h["owner"]]
                mm["ct_ssp_monthly_mortgage_obligation"] = [share] * 12
            elif h["known"]: mm["ct_ssp_monthly_mortgage_obligation"] = [0.0] * 12
            if h["unrelated_entered"] and any(q["kin"] == "other" for q in h["others"]):
                mm["ct_ssp_lives_with_others"] = [there(p, m) and any(there(q, m) and q["kin"] == "other" for q in h["others"]) for m in range(1, 13)]
        out.append((y, mm))
    return out, (round(h["mortgage"] * 12, 2) if h["mode"] == "year" and h["mortgage"] else None)


def told(h):
    """Do the entries say all the facts? 'full', or the fact that is missing."""
    if not h["unrelated_entered"] and any(q["kin"] == "other" for q in h["others"]): return "somebody unrelated isn't entered"
    if h["spouse"] and h["mode"] == "year" and h["mortgage"] and h["owner"] != "joint": return "the entries don't say which spouse owes the mortgage"
    if h["spouse"] and h["others"] and h["mode"] == "year" and h["mortgage"] and h["one_unit"] and any(q["age"] >= 18 for q in h["others"]): return "a third adult in the unit, yearly mortgage"
    if h["spouse"] and not h["known"] and h["mode"] != "month" and h["others"] and not h["rent_joint"] and bool(h["first"]["rent"]) != bool(h["spouse"]["rent"]): return "the entries don't say that one spouse alone owes the rent"
    return "full"


# ---------- drawn homes ----------
ORDINARY = (("couple alone, two rents", 34), ("couple alone, rent on one", 30), ("couple alone, yearly mortgage", 24), ("single renter", 40), ("single owner", 24),
            ("parent with children", 30), ("couple with a child at home", 34), ("grandparent with a grandchild", 14), ("couple with a roommate at home", 10))
IN_CARE = (("third person in care, rent on one", 40), ("third person in care, two rents", 24), ("third person in care, yearly mortgage", 16), ("third person in care, monthly mortgage", 12),
           ("roommate in care", 16), ("third person in a boarding home", 10), ("spouse in care, rent", 22), ("spouse in care, yearly mortgage", 34), ("spouse in care, monthly mortgage", 12), ("spouse in care, child at home", 14))


def draw(year, kind, i):
    r = random.Random(f"{year}|{kind}|{i}")
    dollars = lambda lo, hi: float(r.randrange(lo, hi + 1))
    def income():
        x = r.random()
        return 0.0 if x < .4 else dollars(100, 1100) if x < .95 else dollars(1100, 1900)
    def stay():
        if r.random() < .4: return range(1, 13)
        if r.random() < .5: return range(3, 11)
        first = r.randrange(1, 12); return range(first, min(13, first + r.randrange(1, 11)))
    old = lambda **k: person(r.randrange(65, 92), ss=income(), wages=dollars(100, 900) if r.random() < .08 else 0, **k)
    young = lambda **k: person(r.randrange(30, 60), **k)
    rent, note = dollars(150, 1200), ""
    if kind == "couple alone, two rents": return home(year, kind, old(rent=dollars(80, 700)), old(rent=dollars(80, 700)))
    if kind == "couple alone, rent on one": return home(year, kind, old(rent=rent), old(), known=r.random() < .3)
    if kind == "couple alone, yearly mortgage": return home(year, kind, old(), old(), mortgage=dollars(200, 1500), owner=r.choice(("joint", "joint", "first")))
    if kind == "single renter": return home(year, kind, old(rent=rent) if r.random() < .7 else person(r.randrange(25, 62), ss=income(), rent=rent, disabled=True))
    if kind == "single owner": return home(year, kind, old(), mortgage=dollars(200, 1500))
    if kind == "parent with children":
        return home(year, kind, person(r.randrange(25, 55), ss=income(), rent=rent, disabled=True), others=[person(r.randrange(1, 17), kin="child") for _ in range(r.choice((1, 1, 2)))])
    if kind == "couple with a child at home":
        two, known = r.random() < .4, r.random() < .5
        child = person(r.choice((r.randrange(8, 17), r.randrange(19, 58))), kin="child")
        return home(year, kind, old(rent=rent), old(rent=dollars(80, 600) if two else 0), [child], known=known, rent_joint=not two and not known and r.random() < .6)
    if kind == "grandparent with a grandchild": return home(year, kind, old(rent=rent), others=[person(r.randrange(2, 17), kin="other")], unrelated_entered=r.random() < .5)
    if kind == "couple with a roommate at home": return home(year, kind, old(rent=rent), old(rent=dollars(80, 600)), [young(kin="other")], unrelated_entered=r.random() < .6, one_unit=False)
    away = lambda kin="child", **k: young(kin=kin, care=stay(), **k)
    third_kin = r.choice(("child", "child", "other")) if kind.startswith("third person in care") else "child"
    entered = r.random() < .6
    if kind == "third person in care, rent on one": return home(year, kind, old(rent=rent), old(), [away(third_kin)], known=r.random() < .67, unrelated_entered=entered)
    if kind == "third person in care, two rents": return home(year, kind, old(rent=dollars(80, 700)), old(rent=dollars(80, 700)), [away(third_kin)], unrelated_entered=entered)
    if kind == "third person in care, yearly mortgage": return home(year, kind, old(), old(), [away(third_kin)], mortgage=dollars(200, 1500), one_unit=r.random() < .6, unrelated_entered=entered)
    if kind == "third person in care, monthly mortgage": return home(year, kind, old(), old(), [away(third_kin)], mortgage=dollars(200, 1500), owner=r.choice(("first", "joint")), mode="month", unrelated_entered=entered)
    if kind == "roommate in care": return home(year, kind, old(rent=rent), old(rent=dollars(80, 600) if r.random() < .4 else 0), [away("other")], known=r.random() < .5, unrelated_entered=entered, one_unit=False)
    if kind == "third person in a boarding home": return home(year, kind, old(rent=rent), old(), [young(kin="child", boards=True)], known=r.random() < .67)
    partner = lambda: old(care=stay()) if r.random() < .5 else person(r.randrange(50, 64), care=stay())
    if kind == "spouse in care, rent": return home(year, kind, old(rent=rent), partner(), known=r.random() < .3)
    if kind == "spouse in care, yearly mortgage": return home(year, kind, old(), partner(), mortgage=dollars(200, 1500), owner=r.choice(("joint",) * 6 + ("first",) * 3 + ("spouse",)))
    if kind == "spouse in care, monthly mortgage": return home(year, kind, old(), partner(), mortgage=dollars(200, 1500), owner=r.choice(("joint", "first", "spouse")), mode="month")
    if kind == "spouse in care, child at home": return home(year, kind, old(rent=rent), partner(), [person(r.randrange(8, 17), kin="child")], known=r.random() < .5)
    raise ValueError(kind)


def drawn(year, kinds, share=1.0): return [draw(year, k, i) for k, n in kinds for i in range(max(1, round(n * share)))]
ordinary = lambda year: drawn(year, ORDINARY)
in_care = lambda year: drawn(year, IN_CARE)
history = lambda year: drawn(year, ORDINARY, .3) + drawn(year, IN_CARE, .6)


def neighbour(i, year):
    """Another household before each home: by turns a couple whose third person is in care, an owner whose spouse is in care, and a single renter."""
    if i % 3 == 0: return home(year, "n", person(71, rent=550), person(69), [person(32, care=range(3, 11), kin="child")], known=True)
    if i % 3 == 1: return home(year, "n", person(73), person(60, care=range(3, 11)), mortgage=620)
    return home(year, "n", person(70, ss=640, rent=660))


MARCH_TO_OCTOBER, ALL_YEAR = range(3, 11), range(1, 13)


def named():
    """(title, home, main, now) for 2026: the amounts of the outside reading; None where the reading gives none. By law comes from the rule above, except where a tuple's fifth entry gives it."""
    a, p, k = 2026, person, "named"
    child = lambda care, age=32: p(age, care=care, kin="child")
    return [
        ("couple alone, $450 of rent each", home(a, k, p(76, rent=450), p(75, rent=450)), 5161.20, 5161.20, 5161.20),
        ("single renter, $660", home(a, k, p(76, rent=660)), 1984.20, 1984.20, 1984.20),
        ("parent on SSI, one child, $660 of rent", home(a, k, p(40, rent=660, disabled=True), others=[p(8, kin="child")]), 0, 0, 0),
        ("parent on SSI, two children, $660 of rent", home(a, k, p(40, rent=660, disabled=True), others=[p(8, kin="child"), p(5, kin="child")]), 0, 0, 0),
        ("grandparent with a grandchild, $660, not entered", home(a, k, p(70, rent=660), others=[p(8, kin="other")], unrelated_entered=False), 0, 0, 399.00),
        ("the same, entered", home(a, k, p(70, rent=660), others=[p(8, kin="other")]), 399.00, 399.00, 399.00),
        ("couple, child at home, $550 that one spouse owes", home(a, k, p(71, rent=550), p(69), [child(())], known=True), 2761.20, 2761.20, 2761.20),
        ("couple, adult child in care March to October, $550 that one spouse owes", home(a, k, p(71, rent=550), p(69), [child(MARCH_TO_OCTOBER)], known=True), 2761.20, 4361.20, 4361.20),
        ("couple, child in care all year, rents of $300 and $100", home(a, k, p(70, rent=300), p(69, rent=100), [child(ALL_YEAR, 35)]), 3961.20, 5161.20, 5161.20),
        ("couple, $800 of Social Security each, child in care all year, $200 that one owes", home(a, k, p(71, ss=800, rent=200), p(69, ss=800), [child(ALL_YEAR, 35)], known=True), 1926.60, 1453.20, 1453.20),
        ("owner, spouse of 60 in care March to October, $7,440 of mortgage a year", home(a, k, p(73), p(60, care=MARCH_TO_OCTOBER), mortgage=620), 602.80, 1322.80, 1322.80),
        ("the same, the spouse in care all year", home(a, k, p(73), p(60, care=ALL_YEAR), mortgage=620), 904.20, 1984.20, 1984.20),
        ("the same March to October, the spouse in care alone owes it", home(a, k, p(73), p(60, care=MARCH_TO_OCTOBER), mortgage=620, owner="spouse"), 602.80, 1322.80, 0),
        ("the same, with a monthly mortgage of 0 for the spouse at home", home(a, k, p(73), p(60, care=MARCH_TO_OCTOBER), mortgage=620, owner="spouse", mode="month"), 0, 0, 0),
        ("couple, adult child in the same unit in care all year, $8,112 of mortgage a year", home(a, k, p(71), p(69), [child(ALL_YEAR)], mortgage=676), 361.20, 361.20, 5161.20),
        ("the same, $676 a month entered for one spouse", home(a, k, p(71), p(69), [child(ALL_YEAR)], mortgage=676, owner="first", mode="month"), 2761.20, 5161.20, 5161.20),
        ("couple, roommate in care March to October, $550 that one owes, roommate not entered", home(a, k, p(71, rent=550), p(69), [p(45, care=MARCH_TO_OCTOBER, kin="other", disabled=True)], known=True, one_unit=False, unrelated_entered=False), 2761.20, 4361.20, 4904.40),
        ("the same, roommate entered for the four months at home", home(a, k, p(71, rent=550), p(69), [p(45, care=MARCH_TO_OCTOBER, kin="other", disabled=True)], known=True, one_unit=False), 3304.40, 4904.40, 4904.40),
        ("couple, child at home, one spouse in care March to October, $550 that the other owes", home(a, k, p(71, rent=550), p(69, care=MARCH_TO_OCTOBER), [child(())], known=True), 1280.40, 1280.40, None),
        ("LIMIT third person in care, rents together $399.98", home(a, k, p(70, rent=300), p(69, rent=99.98), [child(ALL_YEAR, 35)]), None, 5160.96, 5160.96),
        ("LIMIT third person in care, rents together $400", home(a, k, p(70, rent=300), p(69, rent=100), [child(ALL_YEAR, 35)]), 3961.20, 5161.20, 5161.20),
        ("LIMIT third person in care, rents together $400.02", home(a, k, p(70, rent=300), p(69, rent=100.02), [child(ALL_YEAR, 35)]), None, 5161.20, 5161.20),
        ("LIMIT spouse in care March to October, mortgage of $4,799.88 a year", home(a, k, p(73), p(60, care=MARCH_TO_OCTOBER), mortgage=399.99), None, 1322.72, 1322.72),
        ("LIMIT spouse in care March to October, mortgage of $4,800 a year", home(a, k, p(73), p(60, care=MARCH_TO_OCTOBER), mortgage=400), None, 1322.80, 1322.80),
        ("LIMIT spouse in care March to October, mortgage of $4,800.12 a year", home(a, k, p(73), p(60, care=MARCH_TO_OCTOBER), mortgage=400.01), None, 1322.80, 1322.80),
    ]


def old_named():
    """(title, home, main's amount by the reading, at the earlier commit, by law): years before July 2022. The new commit has to give main's."""
    p, k = person, "old"
    couple = lambda y, **s: home(y, k, p(76, rent=590, **s), p(75, rent=590, **s))
    return [("couple on SSI, $590 each, 2015", couple(2015), 2631.60, 2234.40, 3794.40), ("2016", couple(2016), 2631.60, 2234.40, 3794.40), ("2018", couple(2018), 2331.60, 1934.40, 3542.40),
            ("2020", couple(2020), 1731.60, 1334.40, 3230.40), ("2021", couple(2021), 1539.60, 1142.40, 3302.40), ("2022", couple(2022), 2271.60, 2073.00, 3717.00),
            ("couple, $645 of Social Security each, $590 each, 2021", couple(2021, ss=645), 351.60, 0, 2114.40), ("single renter, $590, 2015", home(2015, k, p(76, rent=590)), 1308.00, 1308.00, 2088.72)]


def other_years():
    """(title, home, main, now, by law): each year is a run of its own. Worked out by hand."""
    p, k = person, "other"
    small = lambda y, rent=200: home(y, k, p(76, rent=rent), p(75), [p(35, care=ALL_YEAR, kin="child")], known=True)
    return [("2025, single renter, $660", home(2025, k, p(76, rent=660)), 699.00, 699.00, 1833.00),
            ("2025, couple alone, $450 each", home(2025, k, p(76, rent=450), p(75, rent=450)), 2433.00, 2433.00, 4701.00),
            ("2025, couple on SSI, child in care all year, $200 that one owes", small(2025), 1242.15, 651.30, 2301.00),
            ("2025, the same, $550 that one owes", small(2025, 550), 1242.15, 2433.00, 4701.00),
            ("2026, the same, $200 that one owes", small(2026), 2761.20, 2761.20, 2761.20),
            ("2021, the same, $200 that one owes", small(2021), 769.80, 0, None),
            ("2021, the same, $550 that one owes", small(2021, 550), 769.80, 1539.60, None),
            ("2015, the same, $200 that one owes", small(2015), 1315.80, 231.60, None),
            ("2025, owner, spouse of 60 in care March to October, $7,440 of mortgage a year", home(2025, k, p(73), p(60, care=MARCH_TO_OCTOBER), mortgage=620), 75.35, 323.20, 1205.20)]


if __name__ == "__main__":  # the hand amounts alone
    for title, h, main, now, lawful in named():
        got = law(h)
        print("ok " if lawful is None or abs(got - lawful) < 0.02 else "OFF", f"{got:9.2f}", lawful, "|", told(h), "|", title)
    for title, h, main, now, lawful in other_years(): print("other", title, "| by law", law(h), lawful, "| by the rule with main's amounts", law(h, "main"), "| main", main, "now", now)
    for title, h, was, old, lawful in old_named(): print("old", title, "| by law", law(h), lawful, "| by the rule with main's amounts", law(h, "main"), "| main", was)
    for y in YEARS:
        o, c = ordinary(y), in_care(y)
        print(y, "ordinary", len(o), "somebody away", len(c), "with an amount by law", sum(law(h) > 0 for h in o), sum(law(h) > 0 for h in c))
        from collections import Counter
        print("  ", Counter(told(h) for h in o), Counter(told(h) for h in c))
