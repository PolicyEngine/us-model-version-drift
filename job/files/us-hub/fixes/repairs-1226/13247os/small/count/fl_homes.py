"""Made-up homes in Florida, drawn with a fixed seed. Yearly amounts in whole cents, most of them odd."""
import collections
import random
from fractions import Fraction as F
from fl_law import cent, law, tenth_first, year

R = random.Random(20261228)
STATES = [s for s in ("AK AL AR AZ CA CO CT DC DE GA HI IA ID IL IN KS KY LA MA MD ME MI MN MO MS MT NC ND NE NH NJ NM NV NY OH OK OR PA RI SC SD TN TX UT VA VT WA WI WV WY").split()]


def pick(pairs):
    return R.choices([a for a, _ in pairs], [b for _, b in pairs])[0]


def make(group, month, bad=None, state="FL", why=None, most=2):
    why = None if bad == 0 else why or pick([("status", 70), ("time limit", 9), ("student", 7), ("sanction", 14)])
    grown = 2 if why in ("time limit", "student", "sanction") else pick([(1, 40), (2, 48), (3, 12)])
    kids = 0 if why == "time limit" else pick([(0, 20), (1, 20), (2, 24), (3, 15), (4, 9), (5, 5), (6, 3), (7, 2), (8, 2)])
    if why == "status" and grown + kids < 2:
        kids = 1
    people = [{"age": R.randint(20, 54), "eligible": True} for _ in range(grown)]
    people += [{"age": R.randint(7 if why == "sanction" else 1, 17), "eligible": True, "kid": True} for _ in range(kids)]
    if why == "status":
        wrong = min(pick([(1, 65), (2, 35)]), len(people) - 1, most)
        for i in sorted(range(len(people)), key=lambda i: R.random() * (0.35 if i < grown else 1))[:wrong]:
            people[i].update(eligible=False, why="status")
    elif why:
        people[1].update(eligible=False, why=why, **({"student": True} if why == "student" else {}))
    if R.random() < 0.15 and why in (None, "status") and grown > 1:
        people[0].update(age=R.randint(65, 80), old=True)
    for p in people[:grown]:
        reason = p.get("why")
        if p.get("old"):
            p["pension"] = R.randint(0, 3_600_000)
            if p["eligible"] and R.random() < 0.4:
                p["medical"] = R.randint(0, 900_000)
        elif reason == "time limit":
            p["alimony"] = R.randint(0, 1_500_000)
        elif reason == "sanction":
            p["wages"] = R.randint(0, 900_000)
        elif R.random() < 0.8:
            p["business" if R.random() < 0.18 else "wages"] = R.randint(100_000, 4_200_000)
        if reason != "time limit" and R.random() < 0.15:
            p["alimony"] = R.randint(0, 900_000)
        if R.random() < 0.06:
            p["support"] = R.randint(50_000, 600_000)
    home = {"group": group, "month": month, "state": state, "people": people, "rent": R.choice([0, R.randint(300, 2200) * 1200, R.randint(300_000, 2_600_000), R.randint(300_000, 2_600_000)]), "care": 0,
            "allowance": R.choice([0, 0, 0, 437]), "costs": 0}
    if kids and R.random() < 0.45:
        home["care"] = R.choice([R.randint(50, 1200) * 1200, R.randint(60_000, 1_400_000)])
    workers = [p for p in people if p.get("business")]
    if len(workers) == 1 and R.random() < 0.5:
        # `business` is what is left after the costs.
        home["costs"] = R.randint(10_000, workers[0]["business"])
        workers[0]["business"] -= home["costs"]
    return home


def close_to_half(what, month):
    """A home with one member who can't get SNAP, whose wages, rent or care are moved cent by cent until rounding to a tenth of a cent first gives another benefit."""
    home = make("a share just under half a cent", month, why="status", most=1)
    people = home["people"]
    n, k, size = len(people), sum(p["eligible"] for p in people), len(people)
    worker = next(p for p in people if not p["eligible"])
    if what == "wages":
        if worker.get("kid") or worker.get("old"):
            return None
        worker["wages"] = R.randint(600_000, 3_800_000)
        share = F(k, n)
    else:
        home[what] = R.randint(300_000, 1_800_000)
        if what == "care" and not any(p.get("kid") for p in people):
            return None
        share = 1 - (1 - F(k, n)) / size
    where = worker if what == "wages" else home
    for _ in range(9_000):
        where[what] += 1
        rest = F(where[what], 12) * share % 1
        if F(45, 100) <= rest < F(1, 2) and law(home, month)[0] != law(home, month, share=tenth_first)[0]:
            return home
    return None


def listed():
    kid = lambda age: {"age": age, "eligible": True, "kid": True}
    bad = lambda wages, alimony=0: {"age": 35, "eligible": False, "why": "status", "wages": wages, "alimony": alimony}
    homes = []
    def add(name, people, rent=0, state="FL"):
        homes.append({"group": "listed", "name": name, "month": 0, "state": state, "people": people, "rent": rent, "care": 0, "allowance": 0, "costs": 0})
    for name, wages, alimony, rent in (("wages and alimony", 1800052, 394477, 0), ("wages, rent 433", 1800232, 0, 519600), ("wages only", 1824397, 0, 0)):
        for more in (-1, 0, 1):
            add(f"Florida family of five, {name}, {more:+d} cent", [bad(wages + more, alimony), kid(9), kid(7), kid(5), kid(3)], rent)
    for wages in (1817040, 1817052, 1817064):
        add(f"Florida parent and child, half of {wages / 1200}", [bad(wages), kid(9)])
    add("Oregon, 63, three incomes at the limit", [{"age": 63, "eligible": True, "wages": 1560588, "social": 1200588, "pension": 430824}], 1440000, "OR")
    add("Oregon couple, one disqualified under the work rules", [{"age": 40, "eligible": True, "wages": 2400000}, {"age": 40, "eligible": False, "why": "sanction", "wages": 840000}], 0, "OR")
    add("Oregon couple, both eligible, the same wages", [{"age": 40, "eligible": True, "wages": 2400000}, {"age": 40, "eligible": True, "wages": 840000}], 0, "OR")
    return homes


def draw():
    homes = []
    for month, share in ((6, 1), (11, 2)):
        homes += [make("any income, everybody eligible", month, bad=0) for _ in range(667 * share)]
        homes += [make("any income, a member who can't get SNAP", month) for _ in range(333 * share)]
    # homes where rounding to a tenth of a cent first, as the commit before did, decides a dollar
    found = collections.Counter()
    while sum(found.values()) < 360:
        what = R.choice(("wages", "wages", "rent", "care"))
        home = close_to_half(what, R.choice((6, 11)))
        if home:
            homes.append(home)
            found[what] += 1
    print("homes where a tenth of a cent first decides a dollar, by the amount next to half a cent:", dict(found), flush=True)
    for state in STATES * 20:
        homes.append(make("other states", R.choice((6, 11)), bad=R.choice((0, 1, 1)), state=state))
    homes += listed()
    for i, home in enumerate(homes):
        home["id"] = i
    return homes
