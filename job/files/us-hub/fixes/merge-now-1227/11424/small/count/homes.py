"""Made-up Utah homes for 2025 and 2026 and a hand rule for them. Imports nothing of the model.
Source of the rule: R986-200-204, -205, -230, -239 and Table 1 (since October 2022)."""
import random

PAY = {1: 383, 2: 531, 3: 662, 4: 775, 5: 882}
NEED = {1: 329, 2: 456, 3: 568, 4: 665, 5: 757}


def person(role, age, wages=0, pension=0, support=0, school=False, full_time=None, answer=None, receipt=None, pregnant=False, due=None, due_months=(), member=True, child=None):
    """wages: dollars a month, or a list of twelve. answer: None, 'VERIFIED' or 'NOT_VERIFIED'. receipt: {month: True or False}. member and child: the facts by law."""
    return dict(role=role, age=age, wages=wages, pension=pension, support=support, school=school, full_time=full_time, answer=answer, receipt=receipt or {},
                pregnant=pregnant, due=due, due_months=list(due_months), member=member, child=(age < 18) if child is None else child)


def home(year, kind, people, cash=0, land=0, paid_before=(), leaves=None):
    """paid_before: months of the year before (9 to 12) in which the program really paid. leaves: the last month in which the pupil is a child."""
    return dict(year=year, kind=kind, people=people, cash=cash, land=land, paid_before=list(paid_before), leaves=leaves)


def wage(p, m): return p["wages"][m - 1] if isinstance(p["wages"], list) else p["wages"]


def by_month(h):
    """Payment of each month by law. A family takes each payment that it is due, unless it entered that it got none."""
    paid = {m - 12: True for m in h["paid_before"]}; out = []
    for m in range(1, 13):
        child = lambda p: p["child"] and not (h["leaves"] and p["age"] == 18 and m > h["leaves"])
        unit = [p for p in h["people"] if p["member"] and (child(p) or p["role"] == "adult")]
        n = len(unit)
        expecting = any(p["due"] and int(p["due"][5:7]) - 3 <= m <= int(p["due"][5:7]) for p in unit)
        amount = 0.0
        if any(child(p) for p in unit) or expecting:
            gross = sum(wage(p, m) + p["pension"] for p in unit)
            rest = [max(wage(p, m) - 100, 0) for p in unit]
            other = sum(p["pension"] - p["support"] for p in unit)
            recent = any(paid.get(k) for k in range(m - 4, m))
            second = sum(rest) * (0.5 if recent else 1) + other
            third = sum(rest) * 0.5 + other
            if round(gross, 4) <= round(1.85 * NEED[n], 4) and round(second, 4) < NEED[n] and h["cash"] + h["land"] <= 2000:
                amount = min(max(PAY[n] - third, 0), PAY[n])
        out.append(amount)
        paid[m] = amount > 0 and not any(p["receipt"].get(m) is False for p in unit)
    return out


def law(h): return round(sum(by_month(h)), 2)


def draw(year, count, seed):
    r = random.Random(seed); homes = []
    while len(homes) < count:
        couple = r.random() < .4; kids = r.choices([1, 2, 3], [45, 37, 18])[0]
        n = 1 + couple + kids; top = 1.85 * NEED[n]
        adults = [person("adult", r.randint(21, 45)) for _ in range(1 + couple)]
        children = [person("child", r.randint(0, 17)) for _ in range(kids)]
        kind = "no income"; cash = r.choices([0, r.randint(1, 1999), r.randint(2001, 9000)], [70, 25, 5])[0]
        before = ()
        if r.random() < .68:
            kind = "wages, the same all year"; total = round(r.uniform(.05, 1.12) * top)
            both = couple and r.random() < .35
            shares = [total // 2, total - total // 2] if both else [total]
            if r.random() < .3:
                kind = "wages that change"; shape = r.choice(["rise", "start", "stop", "season"])
                k = r.randint(2, 11)
                f = {"rise": [.6 + .8 * i / 11 for i in range(12)], "start": [0 if i < k else 1 for i in range(12)], "stop": [1 if i < k else 0 for i in range(12)], "season": [r.choice([.5, 1, 1.4]) for _ in range(12)]}[shape]
                for a, s in zip(adults, shares): a["wages"] = [round(s * x) for x in f]
            else:
                for a, s in zip(adults, shares): a["wages"] = s
        if r.random() < .08: adults[0]["pension"] = r.randint(5, 60) * 10; kind = "pension, " + kind
        if r.random() < .05: adults[0]["support"] = r.randint(5, 30) * 10; kind = "support paid, " + kind
        x = r.random()
        if "wages" in kind and x < .12:
            before = [12] if r.random() < .5 else [9, 10, 11, 12]; kind = "paid at the end of last year, entered, " + kind
            for a in adults: a["receipt"] = {m - 12: True for m in before}
        elif "wages" in kind and x < .15:
            kind = "entered as unpaid, " + kind
            for a in adults: a["receipt"] = {m: False for m in range(1, 13)}
        elif x > .97:
            kind = "relative outside the case, " + kind; children.append(person("adult", r.randint(50, 70), wages=r.choice([0, r.randint(2, 9) * 100]), member=False))
        elif x > .94:
            kids = [person("child", 18, school=True, child=True)]; kind = "only child a pupil of 18, " + kind; y = r.random()
            if y < .5: kids[0]["full_time"] = True
            if y < .1: kids[0]["answer"] = "VERIFIED"
            if y > .9: kids[0].update(answer="NOT_VERIFIED", full_time=True, child=False)
            children = kids
        elif x > .925:
            due = r.randint(3, 12); children = []; adults = adults[:1]; kind = "pregnant, no child, date entered"
            adults[0].update(wages=0, pension=0, support=0, pregnant=True, due=f"{year}-{due:02d}-28", due_months=range(1, due + 1))
        land = 0
        if r.random() < .02: land = r.randint(500, 9000); kind = "land, " + kind
        if len([p for p in adults + children if p["member"]]) > 5: continue
        homes.append(home(year, kind, adults + children, cash=cash, land=land, paid_before=before))
    return homes


P, K = (lambda **a: person("adult", 30, **a)), (lambda age=5, **a: person("child", age, **a))
RISING = [400, 500, 500, 500, 500, 500, 600, 700, 700, 700, 800, 800]
YEAR, NO = range(1, 13), {m: False for m in range(1, 13)}


def named():
    """(text, home, expected main, expected at 0c2c85fb39); None: not worked out before."""
    y = 2026; pupil = lambda **a: person("child", 18, school=True, child=a.pop("child", True), **a)
    out = [
        ("Parent, child of 5, no income", home(y, "", [P(), K()]), 6372, 6372),
        ("Parent, child of 5, wages 8,400, nothing entered", home(y, "", [P(wages=700), K()]), 2772, 0),
        ("Same, December 2025 entered as paid", home(y, "", [P(wages=700, receipt={0: True}), K()], paid_before=[12]), 2772, 924),
        ("Same, September to December 2025 entered as paid", home(y, "", [P(wages=700, receipt={m: True for m in (-3, -2, -1, 0)}), K()], paid_before=[9, 10, 11, 12]), 2772, 924),
        ("Same, December paid, no payment in 2026, entered", home(y, "", [P(wages=700, receipt={0: True, **NO}), K()], paid_before=[12]), 2772, 924),
        ("Parent, two children, wages 12,000", home(y, "", [P(wages=1000), K(4), K(9)]), 2544, 0),
        ("Couple, two children, wages 5,400 each", home(y, "", [P(wages=450), P(wages=450), K(3), K(7)]), 5100, 0),
        ("Couple, two children, wages 4,800 each", home(y, "", [P(wages=400), P(wages=400), K(3), K(7)]), 5700, 5700),
        ("Couple, child of 4, wages 386 a month each, December paid", home(y, "", [P(wages=386, receipt={0: True}), P(wages=386, receipt={0: True}), K(4)], paid_before=[12]), 4512, 1504),
        ("Parent, child of 4, wages rise from 400 to 800", home(y, "", [P(wages=RISING), K(4)]), 3372, 2036),
        ("Same, entered as unpaid in every month", home(y, "", [P(wages=RISING, receipt=NO), K(4)]), 3372, 2036),
        ("Pupil of 18, only is_in_secondary_school", home(y, "", [P(), pupil()]), 6372, 0),
        ("Pupil of 18, is_full_time_student too", home(y, "", [P(), pupil(full_time=True)]), 6372, 0),
        ("Pupil of 18, full-time and verified", home(y, "", [P(), pupil(full_time=True, answer="VERIFIED")]), 6372, 6372),
        ("Pupil of 18 who won't finish in time, entered", home(y, "", [P(), pupil(full_time=True, answer="NOT_VERIFIED", child=False)]), 6372, 0),
        ("Pupil of 17", home(y, "", [P(), person("child", 17, school=True)]), 6372, 6372),
        ("Child of 18, no school", home(y, "", [P(), person("child", 18, child=False)]), 0, 0),
        ("Pupil of 19", home(y, "", [P(), person("child", 19, school=True, full_time=True, child=False)]), 0, 0),
        ("Parent without income, child of 5, grandmother with wages 8,400", home(y, "", [P(), K(), person("adult", 65, wages=700, member=False)]), 4344, 0),
        ("Parent, child of 5, pension 4,800, support 2,400", home(y, "", [P(pension=400, support=200), K()]), 1572, 3972),
        ("Parent, child of 5, pension 7,200, support 2,400", home(y, "", [P(pension=600, support=200), K()]), 0, 1572),
        ("Pregnant, due July 31, date entered April to July", home(y, "", [person("adult", 28, pregnant=True, due="2026-07-31", due_months=range(4, 8))]), 4596, 1532),
        ("Parent, child of 5, land worth 5,000", home(y, "", [P(), K()], land=5000), 6372, 0),
    ]
    for w in (555.99, 556, 556.01, 843.59, 843.60, 843.61):
        out.append((f"Limit: wages {w} a month, nothing entered", home(y, "", [P(wages=w), K()]), None, None))
        out.append((f"Limit: wages {w} a month, December paid", home(y, "", [P(wages=w, receipt={0: True}), K()], paid_before=[12]), None, None))
    for gap in (3, 4, 5):  # a payment in January, then too much, then 700 again
        months = [0] + [900] * (gap - 1) + [700] * (12 - gap)
        out.append((f"Limit: paid in January, too much for {gap - 1} months, 700 from month {gap + 1}", home(y, "", [P(wages=months), K()]), None, None))
    for m in (8, 9):
        out.append((f"Limit: paid in month {m} of 2025 only, entered", home(y, "", [P(wages=700, receipt={m - 12: True}), K()], paid_before=[m]), None, None))
    return out


def pairs():
    """The same entries, other facts: counted apart. (text, home by the first facts, lawful amount by the other facts)"""
    y = 2026; full = person("child", 18, school=True, child=True); part = person("child", 18, school=True, child=False)
    return [
        ("Wages 8,400, nothing entered: first application / paid since September 2025", home(y, "", [P(wages=700), K()]), law(home(y, "", [P(wages=700), K()], paid_before=[9, 10, 11, 12]))),
        ("Pupil of 18, secondary school entered: full-time all year / part-time", home(y, "", [P(), full]), law(home(y, "", [P(), part]))),
        ("Pupil of 18, secondary school entered: full-time all year / finishes in June", home(y, "", [P(), full]), law(home(y, "", [P(), full], leaves=6))),
    ]


def sets(): return {f"ordinary {y}": draw(y, 420, 11424 + y) for y in (2025, 2026)}
