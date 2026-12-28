"""Made-up homes with a pending asylum application or a visa, 2025 and 2026, with the answer of a hand rule that doesn't import the model.

Federal: 45 CFR 155.20 (Marketplace), CMS SHO 10-006 (Medicaid, CHIP), 26 USC 36B, Rev. Proc. 2024-35 and 2025-25, the 2024 to 2026 poverty guidelines.
States for people without lawful presence: California W&I 14007.8; New York SSL 366(1)(g)(4), PHL 2511(2), notice D61-C0332; 130 CMR 504.006(D); 33 V.S.A. 2092; Apple Health Expansion and Cascade
Care Savings; OmniSalud and C.R.S. 25.5-2-104; Healthier Oregon; DC Alliance; Illinois All Kids.
None in an answer: the entries or the sources can't tell, so the home isn't judged there.
"""
import random

A, P = 8000, 4000  # the benchmark premium entered for each adult and each child on the Marketplace
FPL = {2024: (15060, 5380), 2025: (15650, 5500), 2026: (15960, 5680)}
fpl = lambda year, size: FPL[year][0] + (size - 1) * FPL[year][1]
STATUS, PERMIT, DAYS = "immigration_status_str", "has_asylum_application_employment_authorization", "asylum_application_pending_days"
NEW = ("ASYLUM_APPLICANT", "NONIMMIGRANT")
CHILD = {"CA": 2.66, "NY": 4.05, "MA": 3.05, "VT": 3.17, "WA": 3.17, "CO": 2.65, "OR": 3.05, "DC": 3.24, "PA": 3.19, "IL": 3.18, "TX": 2.06, "OH": 2.11, "MI": 2.17, "AZ": 2.30, "VA": 2.05, "NC": 2.16, "NV": 2.05}
CHILD_ALL = {"CA", "NY", "VT", "WA", "CO", "OR", "DC", "IL"}  # every child, whatever the status
PREGNANT = {"CA": 2.13, "NY": 2.23, "MA": 2.05, "VT": 2.13}  # Medicaid whatever the status
FCEP = {"CA", "WA", "CO", "IL", "MA", "TX", "DC", "OR"}  # a CHIP route for the unborn child
EXPANSION = set(CHILD) - {"TX"}


def lawful(p):  # Medicaid and CHIP; Marketplace from 2025
    s, permit = p[STATUS], p.get(PERMIT, False)
    if s == "CITIZEN" or s == "NONIMMIGRANT":
        return True, True
    if s == "ASYLUM_APPLICANT":
        return permit or (p["age"] < 14 and p.get(DAYS, 0) >= 180), permit or p["age"] < 14
    return False, False


def share(pct, year):  # contribution as a share of income, pct = whole percent of the poverty line
    if year == 2025:
        bands = [(0, 150, 0, 0), (150, 200, 0, 2), (200, 250, 2, 4), (250, 300, 4, 6), (300, 400, 6, 8.5), (400, 10**6, 8.5, 8.5)]
    else:
        bands = [(0, 133, 2.10, 2.10), (133, 150, 3.14, 4.19), (150, 200, 4.19, 6.60), (200, 250, 6.60, 8.44), (250, 300, 8.44, 9.96), (300, 401, 9.96, 9.96)]
    for lo, hi, a, b in bands:
        if lo <= pct < hi:
            return int((a + (b - a) * (pct - lo) / (hi - lo)) * 100 + 0.5 + 1e-9) / 10000
    return None


def law(h):
    """{person: "none" | set of routes that count | None}, credit, OmniSalud, Cascade Care Savings, and the benchmark premium to enter."""
    year, st, income = h["year"], h["state"], sum(p.get("pay", 0) for p in h["people"].values())
    size = len(h["people"])
    now, before = income / fpl(year, size), income / fpl(year - 1, size)
    cover, market = {}, {}
    for n, p in h["people"].items():
        lp, lm = lawful(p)
        citizen, age = p[STATUS] == "CITIZEN", p["age"]
        market[n] = lm
        if p.get("is_pregnant"):
            r = income / fpl(year, size + 1)
            if r > 3.0:
                cover[n] = {"M", "C"} if False else "none"
            elif st in PREGNANT:
                cover[n] = {"M"}
            elif lp or st in FCEP:
                cover[n] = {"M", "C", "O"}
            else:
                cover[n] = "none"
        elif age < 19:
            ok = now <= CHILD[st] and (lp or st in CHILD_ALL)
            cover[n] = {"M", "C", "K", "O"} if ok else "none"
        elif age < 65:
            low = now <= ((2.15 if year == 2025 else 1.38) if st == "DC" else 1.38)  # DC's Alliance page: 138% in 2026
            if citizen:
                cover[n] = {"M"} if low and st in EXPANSION else "none"
            elif not lp:
                cover[n] = {"CA": {"M"} if low and (year == 2025 or p.get("receives_medicaid")) else "none", "WA": {"W"} if low else "none", "OR": {"M", "O"} if low else "none", "DC": {"M"} if low else "none"}.get(st, "none")
            else:
                cover[n] = {"OR": {"M", "O"} if low else "none", "CA": None if low else "none", "DC": None if low else "none"}.get(st, "none")
            if st == "NY" and cover[n] == "none" and lp and now <= 2.0:
                cover[n] = {"E"}
            if (st == "NY" and lp and 2.0 < now <= 2.6) or (st == "OR" and 1.38 < now <= 2.05) or (st == "DC" and lp and now <= 2.15 and not citizen) or (st == "IL" and not citizen and age >= 42 and low) or (age < 21 and lp and not citizen and now <= 1.55):  # under 21 with a permit or a visa: the lawfully residing option differs by state
                cover[n] = None
        else:  # 65 or older, no Medicare
            low = now <= 1.0
            # SSI's method (20 CFR 416.1112 and 1124): $20 and $65 a month and half of the rest of the pay don't count
            countable = max(0, (income / 12 - 85) / 2) * 12 / fpl(year, size)
            if st in ("NY", "CA"):
                low = countable <= 1.38
            elif st == "OR" and not low and countable <= 1.0:
                low = None
            if st == "NY":
                cover[n] = {"M"} if low else "none"
            elif not lp:
                cover[n] = {"CA": {"M"} if low and (year == 2025 or p.get("receives_medicaid")) else "none", "WA": {"W"} if low else "none", "OR": None if low is None else {"M", "O"} if low else "none", "DC": {"M"} if low else "none", "IL": None}.get(st, "none")
            else:
                cover[n] = {"OR": None if low is None else {"M", "O"} if low else "none", "CA": None if low else "none", "DC": None, "IL": None}.get(st, "none")
    # Washington's and Colorado's pages open the state's help to adults who get no federal help because of their status. From 2026 that can be
    # somebody with a permit or a visa under the poverty line (Public Law 119-21, section 71302): not judged there
    left_out = [n for n, p in h["people"].items() if year == 2026 and before < 1 and p[STATUS] in NEW and lawful(p)[0] and p["age"] >= 19 and not p.get("is_pregnant")]
    if st == "WA":
        cover.update({n: None for n in left_out})
    # 42 CFR 435.119(c): a parent joins the adult group only if the child has coverage
    kids = [n for n, p in h["people"].items() if p["age"] < 19 and not p.get("is_pregnant")]
    for n, p in h["people"].items():
        if n not in kids and cover[n] == {"M"} and p[STATUS] == "CITIZEN" and any(cover[k] == "none" and not market[k] for k in kids):
            cover[n] = "none"
    on = {n: market[n] and cover[n] == "none" for n in h["people"]}
    premium = sum((P if h["people"][n]["age"] < 19 else A) for n in on if on[n])
    unsure = any(market[n] and cover[n] is None for n in on) or any(h["people"][n].get("is_pregnant") and market[n] and st in ("TX", "IL", "OR", "DC") for n in on)
    # Blank quarters count as 40, so the entries give somebody of 65 Medicare, and none says since when: not judged
    unsure |= any(market[n] and h["people"][n]["age"] >= 65 for n in on)
    pct = int(before * 100 + 1e-9)
    immigrant = any(on[n] and h["people"][n][STATUS] != "CITIZEN" for n in on)
    s = share(pct, year)
    if not premium or (pct < 100 and not (year == 2025 and immigrant)) or s is None or (year == 2026 and before > 4):
        credit = 0
    else:
        credit = max(0, round(premium - income * (0 if pct < 100 else s), 2))
    if unsure:
        credit = None
    adults_n = [n for n, p in h["people"].items() if p["age"] >= 19 and not market[n] and not p.get("is_pregnant")]
    omni = 0
    if st == "CO" and adults_n and now <= 1.5:
        premium += A * len(adults_n)
        omni = premium
    if st == "CO" and left_out:
        omni = None
    cascade = 0
    if st == "WA":
        if year == 2025 or (credit == 0 and any(on.values())) or credit is None:
            cascade = None
        elif before <= 2.5:
            left = [n for n in adults_n if cover[n] == "none"]
            premium += A * len(left)
            cascade = min(3000 * len(left) + 660 * sum(on.values()), max(0, premium - credit))
    return cover, credit, omni, cascade, premium or A


def person(status, age, pay=0, permit=None, days=None, **more):
    p = {"age": age, STATUS: status, **more}
    if pay:
        p["pay"] = pay
    if permit is not None:
        p[PERMIT] = permit
    if days is not None:
        p[DAYS] = days
    return p


LP, NO = {"permit": True, "days": 500}, {"permit": False, "days": 100}
SINGLE = (12000, 19000, 26000, 34000, 39125, 55000)
TWO, THREE = (12000, 25000, 36000, 50000), (16000, 32000, 46000, 63000)
STATES = ["CA"] * 6 + ["NY"] * 5 + ["WA"] * 3 + ["CO"] * 3 + ["MA"] * 2 + ["VT", "OR", "DC", "IL", "PA", "PA", "TX", "TX"]


def drawn():
    r, homes = random.Random(13101), []

    def add(kind, ordinary, year, state, people, true=None, both=False):
        homes.append({"kind": kind, "ordinary": ordinary, "year": year, "state": state, "people": people, "true": true or people, "couple": both})

    for i in range(1500):
        year, st = 2025 + i % 2, r.choice(STATES)
        k = i % 20
        permit = r.random() < 0.65
        fact = LP if permit else NO
        applicant = lambda age, pay=0, **m: person("ASYLUM_APPLICANT", age, pay, **fact, **m)
        enrolled = {"receives_medicaid": True} if st == "CA" and year == 2026 and r.random() < 0.6 else {}
        if k < 4:
            add("single worker on a visa", True, year, st, {"a": person("NONIMMIGRANT", r.randint(22, 45), r.choice(SINGLE))})
        elif k < 7:
            add("single applicant with a permit", True, year, st, {"a": person("ASYLUM_APPLICANT", r.randint(20, 60), r.choice(SINGLE), **LP)})
        elif k < 10:
            add("single applicant without a permit", True, year, st, {"a": person("ASYLUM_APPLICANT", r.randint(20, 60), r.choice((0, 0) + SINGLE[:4]), **NO, **enrolled)})
        elif k < 13:
            pay = r.choice(TWO if st != "TX" else TWO[:3])
            child = person("CITIZEN", r.randint(1, 12)) if r.random() < 0.5 else person("ASYLUM_APPLICANT", r.randint(3, 17), permit=False, days=r.choice((30, 179, 180, 400, 900)))
            add("one parent who applied, " + ("child a citizen" if child[STATUS] == "CITIZEN" else "child an applicant"), True, year, st, {"a": applicant(r.randint(23, 50), pay, **({} if permit else enrolled)), "c": child})
        elif k < 15:
            pay = r.choice(THREE if st != "TX" else THREE[:3])
            add("couple with permits and a citizen child", True, year, st, {"a": person("ASYLUM_APPLICANT", r.randint(25, 45), pay, **LP), "b": person("ASYLUM_APPLICANT", r.randint(25, 45), **LP), "c": person("CITIZEN", r.randint(1, 12))}, both=True)
        elif k == 15:
            add("citizen married to somebody on a visa", True, year, st, {"a": person("CITIZEN", r.randint(25, 45), r.choice((25000, 36000, 52875, 70000))), "b": person("NONIMMIGRANT", r.randint(25, 45))}, both=True)
        elif k == 16:
            s2 = r.choice(["CA", "NY", "MA", "VT", "WA", "CO", "DC", "PA", "IL", "OR"])
            visa = r.random() < 0.3
            add("pregnant", False, year, s2, {"a": person("NONIMMIGRANT", r.randint(20, 40), r.choice((0, 10000, 18000)), is_pregnant=True) if visa else applicant(r.randint(20, 40), r.choice((0, 10000, 18000)), is_pregnant=True)})
        elif k == 17:
            s2 = r.choice(["NY", "NY", "CA", "WA", "CO", "OR", "MA", "VT", "PA", "TX"])
            visa, e2 = r.random() < 0.3, {"receives_medicaid": True} if s2 == "CA" and r.random() < 0.6 else {}
            pay = r.choice((0, 12000, 26000))
            add("65 or older", False, year, s2, {"a": person("NONIMMIGRANT", r.randint(65, 80), pay) if visa else applicant(r.randint(65, 80), pay, **({} if permit else e2))})
        elif k == 18:
            s2 = r.choice(["PA"] * 5 + ["OH", "MI", "AZ", "VA", "NC", "NV", "CA", "NY", "CO", "WA", "IL", "VT"])
            pay = r.choice((12000, 25000, 28000, 36000) if s2 == "PA" else (25000, 28000, 36000))
            add("citizen parent, child of 14 to 17 who applied, no permit", False, year, s2, {"a": person("CITIZEN", r.randint(33, 55), pay), "c": person("ASYLUM_APPLICANT", r.randint(14, 17), permit=False, days=r.choice((30, 180, 400)))})
        else:
            p = person("ASYLUM_APPLICANT", r.randint(20, 60), r.choice(SINGLE))
            add("permit left blank", False, year, st, {"a": p}, {"a": {**p, PERMIT: True}})
    for i in range(240):  # nothing may move
        year, st, s = 2025 + i % 2, r.choice(STATES), ("CITIZEN", "LEGAL_PERMANENT_RESIDENT", "REFUGEE", "TPS", "DACA", "UNDOCUMENTED", "COFA_RESIDENT", "ASYLEE")[i % 8]
        people = {"a": person(s, r.choice((22, 35, 50, 67)), r.choice((0,) + TWO), years_since_us_entry=r.choice((2, 10)))}
        if r.random() < 0.6:
            people["c"] = person(r.choice((s, "CITIZEN", "UNDOCUMENTED")), r.randint(1, 18))
        add("older status", True, year, st, people)
    return homes


def limits():
    homes = []

    def add(note, year, state, people):
        homes.append({"kind": "limit", "note": note, "ordinary": False, "year": year, "state": state, "people": people, "true": people, "couple": False})

    child = lambda age, days: person("ASYLUM_APPLICANT", age, permit=False, days=days)
    for year in (2025, 2026):
        for st in ("CA", "NY", "WA", "CO", "OR", "MA", "VT", "PA"):
            for age, days in ((13, 179), (13, 180), (13, 181), (14, 179), (14, 180), (18, 400), (19, 400)):
                add(f"alone, {age}, {days} days", year, st, {"a": child(age, days)})
        for st in ("NY", "CA", "PA"):
            for age in (64, 65):
                for who in ("no permit", "permit", "visa"):
                    p = person("NONIMMIGRANT", age, 12000) if who == "visa" else person("ASYLUM_APPLICANT", age, 12000, permit=who == "permit")
                    add(f"alone, {age}, {who}, $12,000", year, st, {"a": p})
        for age, days in ((13, 179), (13, 180), (14, 180), (18, 180)):
            add(f"citizen parent of 38 with $28,000, child of {age}, {days} days", year, "PA", {"a": person("CITIZEN", 38, 28000), "c": child(age, days)})
        for pay in (39125, 39126):
            add(f"Washington, 40, no permit, ${pay:,}", year, "WA", {"a": person("ASYLUM_APPLICANT", 40, pay, permit=False)})
    return homes


# note, year, state, people, extra tax unit entries, {output: expected}; expected None = the twin's amount
def named():
    one = lambda **p: {"a": person("ASYLUM_APPLICANT", p.pop("age"), p.pop("pay", 0), permit=p.pop("permit", False), **p)}
    N = [
        ("CA, 15, no income: Medi-Cal", 2026, "CA", one(age=15), None, {"medicaid": 5657.88}),
        ("CA, 65, no income, already has Medi-Cal", 2026, "CA", one(age=65, receives_medicaid=True), None, {"medicaid": 11667.64}),
        ("the same without Medi-Cal before", 2026, "CA", one(age=65), None, {"medicaid": 0}),
        ("CA, 30, pregnant, no income", 2027, "CA", one(age=30, is_pregnant=True), None, {"medicaid": 8537.51, "chip": 0}),
        ("CA, applicant of 27 with $53,081 and applicant child of 5, both 108 days: the child", 2026, "CA", {"c": person("ASYLUM_APPLICANT", 5, permit=False, days=108), "a": person("ASYLUM_APPLICANT", 27, 53081, permit=False, days=108)}, None, {"medicaid": 5657.88}),
        ("NY, 65, no income", 2027, "NY", one(age=65), None, {"medicaid": 23812.79}),
        ("NY, 65, no income, permit", 2027, "NY", one(age=65, permit=True), None, {"medicaid": 23812.79}),
        ("NY, 65, no income, visa", 2027, "NY", {"a": person("NONIMMIGRANT", 65)}, None, {"medicaid": 23812.79}),
        ("NY, 15, no income: Child Health Plus", 2027, "NY", one(age=15), None, {"medicaid": 0, "chip": 1806.55}),
        ("NY, 30, pregnant, no income", 2027, "NY", one(age=30, is_pregnant=True), None, {"medicaid": 6619.83, "chip": 0}),
        ("MA, 30, pregnant, no income", 2027, "MA", one(age=30, is_pregnant=True), None, {"medicaid": 10346.51, "chip": 0}),
        ("VT, 30, pregnant, no income", 2027, "VT", one(age=30, is_pregnant=True), None, {"medicaid": 9755.75}),
        ("WA, 40, no income: Apple Health Expansion", 2026, "WA", one(age=40), None, {"wa_apple_health_expansion_eligible": 1, "wa_apple_health_cost_if_enrolled": None}),
        ("WA, 40, $30,000: Cascade Care Savings", 2026, "WA", one(age=40, pay=30000), None, {"wa_cascade_care_savings_member_amount": 3000}),
        ("CO, 40, $20,000, benchmark premium $8,000: OmniSalud", 2026, "CO", one(age=40, pay=20000), 8000, {"co_omnisalud": 8000}),
        ("PA, citizen parent of 38 with $30,000, child of 14, 180 days", 2027, "PA", {"a": person("CITIZEN", 38, 30000), "c": person("ASYLUM_APPLICANT", 14, permit=False, days=180)}, None, {"medicaid": 0, "aca_ptc": 6756.24}),
        ("PA, 40, no permit, $20,000 (doesn't move)", 2026, "PA", one(age=40, pay=20000), None, {"medicaid": 0, "aca_ptc": 0}),
        ("OR, 10, no permit, $50,000 of a parent on a visa: Healthier Oregon", 2026, "OR", {"c": person("ASYLUM_APPLICANT", 10, permit=False, days=60), "a": person("NONIMMIGRANT", 35, 50000)}, None, {"or_healthier_oregon_eligible": 1}),
        ("OR, 40, no permit, no income", 2026, "OR", one(age=40), None, {"or_healthier_oregon_eligible": 1, "is_medicaid_eligible": 1}),
        ("DC, 40, permit, no income (doesn't move)", 2026, "DC", one(age=40, permit=True), None, {"medicaid": 0}),
        ("CA, 40, permit, no income, had Medi-Cal (doesn't move)", 2025, "CA", one(age=40, permit=True, receives_medicaid=True), None, {"medicaid": 0}),
        ("CA, 40, visa, no income (doesn't move)", 2025, "CA", {"a": person("NONIMMIGRANT", 40)}, None, {"medicaid": 0}),
    ]
    return [{"kind": "named", "note": n, "ordinary": False, "year": y, "state": s, "people": p, "true": p, "couple": False, "slcsp": q, "want": w} for n, y, s, p, q, w in N]


def stand_in(h):  # the home as main can take it
    return {n: {**{k: v for k, v in p.items() if k not in (PERMIT, DAYS)}, STATUS: "UNDOCUMENTED" if p[STATUS] in NEW else p[STATUS]} for n, p in h["people"].items()}


def all_homes():
    homes = drawn() + limits()
    for h in homes:
        if h["kind"] == "older status":
            h["law"], h["slcsp"], h["slcsp_main"] = None, A, A
            continue
        *h["law"], h["slcsp"] = law({**h, "people": h["true"]})
        h["slcsp_main"] = law({**h, "people": stand_in(h)})[4]
    homes += named()
    for i, h in enumerate(homes):
        h["id"] = i
        h.setdefault("note", h["kind"])
        h.setdefault("slcsp_main", h["slcsp"])
    return homes


if __name__ == "__main__":
    import collections

    H = all_homes()
    print(len(H), collections.Counter(h["kind"] for h in H))
    for h in H[:40]:
        print(h["year"], h["state"], h["kind"], h["people"], h["law"], h["slcsp"], h["slcsp_main"])
