"""Made-up Pennsylvania homes. facts holds what is true, entered what a user types. Amounts in cents for a year."""
import random
import pa_law as L

PLACE = {"P": "PERSONAL_CARE", "D": "DOMICILIARY_CARE"}
SEED = 2026122806


def someone(r, age, place="H", rich=1.0):
    kind = r.random()
    p = dict(age=age, place=place, blind=False, pension=0, benefits=0, wages=0, savings=0, costs=0, help=False, help_value=0)
    if age >= 65:
        p["benefits"] = int(r.triangular(30000, 330000, 150000) * rich) * 12 if r.random() < .88 else 0
        p["pension"] = r.randrange(5000, 170000) * 12 + r.randrange(12) if r.random() < .55 else 0
        p["wages"] = r.randrange(30000, 300000) * 12 + r.randrange(12) if kind < .06 else 0
    p["savings"] = r.choice([0, 0, 0, 0, 30000, 90000, 150000, 190000, 200000, 200001, 230000, 240000, 240001, 260000, 500000, 2500000])
    p["costs"] = r.randrange(10000, 260000) * 12 + r.randrange(12) if r.random() < .25 else 0
    return p


def care_couple(r, year, how):
    places = r.choices(["PP", "PH", "HP", "DH", "HD", "PD", "DD"], [36, 20, 16, 6, 6, 5, 11])[0]
    split = L.splits(places)
    people = []
    for k in places:
        young = k == "H" and how == "year" and r.random() < .1
        blind = how == "year" and not young and r.random() < .06
        age = r.randrange(60, 64) if young else r.randrange(30, 64) if blind else r.randrange(66, 96)
        p = someone(r, age, k, .8)
        p["blind"] = blind
        if young or blind:
            p["benefits"] = 0
            p["pension"] = r.randrange(20000, 190000) * 12 + r.randrange(12) if r.random() < .8 else 0
        if young and r.random() < .5:
            p["wages"] = r.randrange(50000, 400000) * 12
        if how != "costs" and r.random() < .1:
            p["help"], p["help_value"] = True, r.choice([0, 0, r.randrange(5000, 50000)])
        people.append(p)
    a, b = people
    plain = not any(p["blind"] or p["age"] < 65 for p in people)
    move, december = 0, False
    if how == "months":
        move = r.randrange(2, 13)
    elif how == "year" and split and places != "PD" and plain:
        move = int(r.randrange(32) == 0)       # the month of the move is spread evenly over about 32 months
        december = r.random() < .1
    owes = [split and bool(q["costs"]) and r.random() < .5 for q in (b, a)]
    return dict(people=people, places=places, move=move, december=december, owes=owes, year=year, how=how)


def care_homes():
    homes = []
    for year in (2025, 2026):
        r = random.Random(SEED + year)
        for how, n in (("year", 480), ("months", 90), ("costs", 80)):
            for _ in range(n):
                homes.append(dict(care_couple(r, year, how), set="care home couples"))
        for _ in range(60):
            p = someone(r, r.randrange(66, 96), r.choice("PPD"), .8)
            homes.append(dict(people=[p], places=p["place"], move=0, december=False, owes=[False], year=year, how="year", set="one person in a care home"))
    for h in homes:
        if h["how"] == "months" and h["places"] in ("DD", "PD"):
            h["places"] = "PP"
            for p in h["people"]:
                p["place"] = "P"
    return homes


def ordinary():
    """Homes as they come: mostly without anybody in a care home."""
    homes = []
    for year in (2025, 2026):
        r = random.Random(SEED * 3 + year)
        for _ in range(500):
            t = r.choices(["one adult", "one older person", "older couple", "couple", "family", "one parent", "disabled adult", "older parent with a family"], [22, 16, 15, 12, 19, 8, 5, 3])[0]
            people, units = [], []
            def add(age, unit, **k):
                p = someone(r, age); p.update(k); people.append(p); units.append(unit); return p
            wage = lambda: int(r.lognormvariate(12.7, .8)) * 12 if r.random() < .85 else 0
            if t == "one adult": add(r.randrange(19, 65), 0, wages=wage())
            elif t == "one older person": add(r.randrange(65, 96), 0, place="P" if r.random() < .04 else "H")
            elif t == "older couple":
                x = r.random()
                places = "PP" if x < .015 else "PH" if x < .045 else "HH"
                for k in places: add(r.randrange(65, 92), 0, place=k)
            elif t == "couple":
                for _i in range(2): add(r.randrange(20, 65), 0, wages=wage())
            elif t in ("family", "one parent"):
                for _i in range(2 if t == "family" else 1): add(r.randrange(22, 55), 0, wages=wage())
                for _i in range(r.choice([1, 1, 2, 2, 3])): add(r.randrange(0, 18), 0, savings=0)
            elif t == "disabled adult": add(r.randrange(20, 64), 0, blind=True, pension=r.randrange(0, 150000) * 12)
            else:
                add(r.randrange(66, 92), 1)
                for _i in range(2): add(r.randrange(25, 60), 0, wages=wage())
                add(r.randrange(0, 18), 0, savings=0)
            for p in people:
                if p["age"] < 19: p["costs"] = 0
            places = "".join(p["place"] for p in people)
            homes.append(dict(people=people, units=units, places=places, move=0, december=False, owes=[False] * len(people), year=year, how="year", set="ordinary homes", type=t))
    return homes


def named():
    """The rows of the description, with the answer by law written out."""
    base = dict(age=70, place="H", blind=False, pension=0, benefits=0, wages=0, savings=0, costs=0, help=False, help_value=0)
    P = lambda place="H", pension=0, **k: {**base, "place": place, "pension": round(pension * 1200), **k}
    rows = [
        ("both in a personal care home, 1,700 and 1,100", [P("P", 1700), P("P", 1100)], [0, 1], {}),
        ("both, 1,600 each", [P("P", 1600), P("P", 1600)], [1, 1], {}),
        ("700 in the home, 1,400 at home", [P("P", 700), P("H", 1400)], [1, 0], {}),
        ("900 in the home, 1,200 at home", [P("P", 900), P("H", 1200)], [1, 1], {}),
        ("1,100 in domiciliary care, 1,700 at home", [P("D", 1100), P("H", 1700)], [1, 0], {}),
        ("700 in domiciliary care, 1,400 at home", [P("D", 700), P("H", 1400)], [1, 0], {}),
        ("both, 1,000 with 2,500 saved, and 1,100", [P("P", 1000, savings=250000), P("P", 1100)], [0, 1], {}),
        ("both, 1,000 and 1,100, 1,900 saved each", [P("P", 1000, savings=190000), P("P", 1100, savings=190000)], [1, 1], {}),
        ("1,200 in the home, spouse of 60 at home with wages of 4,000", [P("P", 1200), P("H", 0, age=60, wages=4800000)], [1, 0], {}),
        ("400 and 2,300 saved in the home, 1,300 at home", [P("P", 400, savings=230000), P("H", 1300)], [1, 1], {}),
        ("400 and 2,400.01 saved in the home, 1,300 at home", [P("P", 400, savings=240001), P("H", 1300)], [0, 1], {}),
        ("both, 1,750 with own costs of 1,500 a month, and 1,000", [P("P", 1750, costs=1800000), P("P", 1000)], [1, 1], {}),
        ("both, 1,800, and 300 with costs of 1,400 a month, first spouse owes them too", [P("P", 1800), P("P", 300, costs=1680000)], [1, 1], dict(owes=[True, False])),
        ("both, 1,800, and 300 with costs of 1,400 a month, only the patient owes them", [P("P", 1800), P("P", 300, costs=1680000)], [0, 1], {}),
        ("900 with costs of 3,000 a month in the home, 1,400 at home, only the patient owes them", [P("P", 900, costs=3600000), P("H", 1400)], [1, 0], {}),
        ("the same, the spouse at home owes them too", [P("P", 900, costs=3600000), P("H", 1400)], [1, 1], dict(owes=[False, True])),
        ("the same with the entry, only the patient owes them", [P("P", 900, costs=3600000), P("H", 1400)], [1, 0], dict(how="costs")),
        ("the same with the entry, the spouse at home owes them too", [P("P", 900, costs=3600000), P("H", 1400)], [1, 1], dict(how="costs", owes=[False, True])),
        ("1,400 in the home, 700 at home with help for the shelter there", [P("P", 1400), P("H", 700, help=True)], [1, 1], {}),
        ("700 in the home with help, 1,340 at home", [P("P", 700, help=True), P("H", 1340)], [1, 1], {}),
        ("both moved in in January, 1,700 and 1,100, December not entered", [P("P", 1700), P("P", 1100)], [1, 1], dict(move=1)),
        ("both moved in in January, 1,700 and 1,100, December entered", [P("P", 1700), P("P", 1100)], [1, 1], dict(move=1, december=True)),
        ("one moved in in January, 700, the other at home, 1,400, December not entered", [P("P", 700), P("H", 1400)], [1, 1], dict(move=1)),
        ("one moved in in January, 700, the other at home, 1,400, December entered", [P("P", 700), P("H", 1400)], [1, 1], dict(move=1, december=True)),
        ("both moved in in June, 1,700 and 1,100", [P("P", 1700), P("P", 1100)], [1, 1], dict(move=6, how="months")),
        ("both in domiciliary care, 1,700 and 1,100", [P("D", 1700), P("D", 1100)], [1, 1], {}),
        ("both at home, 900 and 600", [P("H", 900), P("H", 600)], [1, 1], {}),
        ("both at home, 1,000 and 1,100", [P("H", 1000), P("H", 1100)], [0, 0], {}),
        ("one person in a personal care home, 1,640", [P("P", 1640)], [1], {}),
        ("one person in a personal care home, 1,700", [P("P", 1700)], [0], {}),
        ("two blind spouses of 50 in the home, 1,700 and 1,100", [P("P", 1700, age=50, blind=True), P("P", 1100, age=50, blind=True)], [0, 1], {}),
        ("both in a personal care home in 2025, 1,650 and 1,100", [P("P", 1650), P("P", 1100)], [0, 1], dict(year=2025)),
        ("both in a personal care home in 2024, 1,650 and 1,100", [P("P", 1650), P("P", 1100)], [0, 1], dict(year=2024)),
        ("both in a personal care home in 2022, 1,350 and 900", [P("P", 1350), P("P", 900)], [0, 1], dict(year=2022)),
    ]
    out = []
    for name, people, law, k in rows:
        h = dict(people=people, places="".join(p["place"] for p in people), move=0, december=False, owes=[False] * len(people), year=2026, how="year", set="named", name=name, by_hand=law)
        h.update(k); out.append(h)
    return out


def all_homes():
    homes = named() + care_homes() + ordinary()
    for i, h in enumerate(homes):
        h["id"] = i
        h.setdefault("units", [0] * len(h["people"]))
        pair = len(h["people"]) == 2 and h["units"] == [0, 0] and all(p["age"] >= 19 for p in h["people"])
        h["pair"] = pair
        h["split"] = pair and L.splits(h["places"])
        care = set(h["places"]) & {"P", "D"}
        if h["year"] not in L.RATES:
            h["law"] = [bool(x) for x in h["by_hand"]]
        elif pair and (care or h["set"] == "named"):
            h["law"] = L.spouses(*h["people"], h["year"], h["move"], h["owes"])
        elif care:
            h["law"] = [bool(L.alone(p, h["year"])) for p in h["people"]] if len(h["people"]) == 1 else None
        else:
            h["law"] = [bool(L.alone(p, h["year"])) for p in h["people"]] if h["set"] == "named" else None
        if "by_hand" in h:
            assert h["law"] == [bool(x) for x in h["by_hand"]], (h["name"], h["law"])
    return homes


def typed(h):
    """What the user enters for each person: {variable: value or {period: value}}."""
    year, out = h["year"], []
    money = lambda c: round(c / 100, 2)
    for i, p in enumerate(h["people"]):
        v = {"age": p["age"]}
        for key, name in (("wages", "employment_income"), ("pension", "taxable_private_pension_income"), ("benefits", "social_security_retirement"), ("savings", "bank_account_assets"), ("costs", "other_medical_expenses")):
            if p[key]:
                v[name] = money(p[key])
        if p["blind"]:
            v["is_blind"] = True
        if p["help"]:
            v["ssi_receives_outside_shelter_support"] = True
            if p["help_value"]:
                v["ssi_shelter_support_value"] = money(p["help_value"] * 12)
        if p["place"] in PLACE:
            home = PLACE[p["place"]]
            if h["move"] > 1:
                v["pa_ssp_care_home"] = {f"{year}-{m:02d}": home for m in range(h["move"], 13)}
            elif h["december"]:
                v["pa_ssp_care_home"] = {f"{year - 1}-12": "NONE" if h["move"] else home, str(year): home}
            else:
                v["pa_ssp_care_home"] = home
        if h["how"] == "costs":
            q = h["people"][1 - i]
            r = L.RATES[year]
            if h["split"]:
                c, poor = L.countable(*L.month(p), L.support(p, r["one"])), r["poor1"]
            else:
                (ua, ea), (ub, eb) = L.month(p), L.month(q)
                c, poor = L.countable(ua + ub, ea + eb), r["poor2"]
            v["medicaid_medically_needy_medical_expenses"] = money(p["costs"] + (q["costs"] if h["owes"][i] else 0) + 12 * L.premium(p, c, poor, year))
        out.append(v)
    return out


if __name__ == "__main__":
    import collections
    H = all_homes()
    print(len(H), collections.Counter((h["set"], h["year"]) for h in H))
    print("split", sum(h["split"] for h in H), "ordinary with a split", sum(h["split"] for h in H if h["set"] == "ordinary homes"), "January moves", sum(h["move"] == 1 for h in H), "with December", sum(h["december"] for h in H))
    print("law yes among split spouses", collections.Counter(x for h in H if h["split"] for x in h["law"]))
