"""Made-up homes in Oregon and elsewhere, drawn with a fixed seed. Amounts are yearly, in cents where drawn near a limit."""
import random
from fractions import Fraction as F
from law import printed

R = random.Random(20261227)
STATES = [s for s in ("AK AL AR AZ CA CO CT DC DE FL GA HI IA ID IL IN KS KY LA MA MD ME MI MN MO MS MT NC ND NE NH NJ NM NV NY OH OK PA RI SC SD TN TX UT VA VT WA WI WV WY").split()]


def pick(pairs):
    return R.choices([a for a, _ in pairs], [b for _, b in pairs])[0]


def make(group, year, month, state="OR", bad=None, near=False, why="status"):
    grown = 2 if why in ("time limit", "student") else pick([(1, 15), (2, 70), (3, 15)])
    kids = pick([(0, 25), (1, 18), (2, 20), (3, 13), (4, 8), (5, 5), (6, 4), (7, 3), (8, 2), (9, 2)])
    if why == "time limit":
        kids = 0
    people = [{"age": R.randint(20, 59), "eligible": True, "wages": 0, "other": 0} for _ in range(grown)]
    people += [{"age": R.randint(1, 17), "eligible": True, "wages": 0, "other": 0, "kid": True} for _ in range(kids)]
    if bad is None:
        bad = pick([(1, 65), (2, 35)])
    bad = min(bad, len(people) - 1)
    order = sorted(range(len(people)), key=lambda i: R.random() * (0.35 if i < grown else 1))
    for i in (order[:bad] if why == "status" else [1] if bad else []):
        people[i]["eligible"] = False
        people[i]["why"] = why
        if why == "student":
            people[i]["student"] = True
    if R.random() < 0.12 and why == "status":
        people[0].update(age=R.randint(65, 80), old=True)
    earners = [p for p in people[:grown] if not p.get("old")]
    for p in people[:grown]:
        if p.get("old") or R.random() < 0.12 or p.get("why") == "time limit":
            p["other"] = R.randint(0, 2500) * 12 if R.random() < 0.7 else R.randint(0, 30000)
        if not p.get("old") and p.get("why") != "time limit" and R.random() < 0.75:
            p["wages"] = R.randint(1000, 60000)
    home = {"group": group, "year": year, "month": month, "state": state, "people": people,
            "rent": R.choice([0, R.randint(300, 3500) * 12, R.randint(3600, 42000)]), "care": 0}
    if kids and R.random() < 0.6:
        home["care"] = R.choice([R.randint(50, 2500) * 12, R.randint(600, 30000)])
    if near:
        members = [p for p in people if not p.get("student")]
        n, k = len(members), sum(p["eligible"] for p in members)
        first = year if month >= 3 else year - 1
        way = pick([("whole", 55), ("part", 30), ("between", 15)]) if n != k else "whole"
        gap = R.choice([0, F(1, 1200), F(-1, 1200), F(1, 100), F(-1, 100), F(R.randint(-99, 99), 100), F(R.randint(-150, 150)), F(R.randint(-6000, 6000), 100)])
        if way == "whole":
            goal, part = printed(first, n) + gap, F(1)
        elif way == "part":
            goal, part = printed(first, k) + gap, F(k, n)
        else:
            low, high = sorted((printed(first, k), printed(first, n)))
            goal, part = F(R.randint(low, max(high, low + 1))), F(k, n)
        worker = R.choice(earners or people[:1])
        for p in people:
            if p is not worker:
                p["wages"] = int(p["wages"] * R.random()) if R.random() < 0.6 else 0
                p["other"] = int(p["other"] * R.random())
        worker["other"] = 0
        rest = sum(F(p["wages"] + p["other"]) / 12 * (1 if p["eligible"] else part) for p in members if p is not worker)
        want = (goal - rest) / (1 if worker["eligible"] else part) * 12
        if want < 0:
            for p in people:
                if p is not worker:
                    p["wages"] = p["other"] = 0
            want = goal / (1 if worker["eligible"] else part) * 12
        field = "other" if worker.get("old") or worker.get("why") == "time limit" else "wages"
        worker["wages"] = worker["other"] = 0
        worker[field] = round(float(want), 2)
    return home


def draw():
    homes = []
    def add(count, **about):
        homes.extend(make(**about) for _ in range(count))
    for month in (1, 6, 11):
        add(400, group="any income", year=2026, month=month)
        add(400, group="near a limit", year=2026, month=month, near=True)
        add(70, group="time limit", year=2026, month=month, why="time limit", near=month != 1)
        add(70, group="ineligible student", year=2026, month=month, why="student", near=True)
        add(120, group="nobody ineligible, near the limit", year=2026, month=month, bad=0, near=True)
        add(80, group="nobody ineligible, any income", year=2026, month=month, bad=0)
        homes.extend(make("other states", 2026, month, state=R.choice(STATES), near=R.random() < 0.7) for _ in range(330))
    for year in (2022, 2023, 2024, 2025):
        add(200, group="earlier years, the test only", year=year, month=6, near=True)
    add(300, group="2019, ineligible member", year=2019, month=6, near=True)
    add(100, group="2019, nobody ineligible", year=2019, month=6, near=True, bad=0)
    a = lambda age, wages=0, **more: {"age": age, "eligible": True, "wages": wages, "other": 0, **more}
    bad = lambda wages=0: {"age": 40, "eligible": False, "why": "status", "wages": wages, "other": 0}
    kids = lambda *ages: [a(age, kid=True) for age in ages]
    for name, people, rent, care in (
        ("couple, both earn", [a(40, 24000), bad(15840)], 0, 0),
        ("couple, the ineligible one doesn't earn", [a(40, 31920), bad()], 0, 0),
        ("couple with three children, both earn", [a(40, 54000), bad(15000), *kids(5, 7, 9)], 18000, 15000),
        ("couple with three children, the ineligible one doesn't earn", [a(40, 66000), bad(), *kids(5, 7, 9)], 18000, 15000),
        ("couple with seven children, both earn", [a(40, 96300), bad(13500), *kids(3, 5, 7, 9, 11, 13, 15)], 41160, 20088),
        ("couple, only the ineligible one earns, whole income over the limit", [a(40), bad(60000)], 0, 0),
        ("couple, low earnings", [a(40, 12000), bad(6000)], 12000, 0),
        ("couple, both eligible, $3,606 a month", [a(40, 24000), a(40, 19272)], 0, 0),
    ):
        homes.append({"group": "listed", "name": name, "year": 2026, "month": 0, "state": "OR", "people": people, "rent": rent, "care": care})
    for i, home in enumerate(homes):
        home["id"] = i
    return homes
