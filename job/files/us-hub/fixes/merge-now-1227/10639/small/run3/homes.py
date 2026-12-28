"""Made-up homes for Colorado's Old Age Pension and Orange County's General Relief, 2025 and 2026, and the amounts worked out by hand. Nothing here imports the model.

Colorado: 9 CCR 2503-5, 3.520.71(A)(1) (resources below the limit), 3.520.72(A), (C) (client and spouse; separation by decree), 3.520.63(D), 3.533, 3.534, the grant standards of 2025 and 2026.
Orange County: General Relief regulations 60.2.a, 60.2.b, 60.4.c, 80.2.d. A home holds the facts (each car, each loan, the decree) and says which of them were entered.
Modes: main (each client's own savings, up to the limit; $4,650 off all vehicles, no loans), old and new (the change), law (the facts).
"""
import math
import random
from fractions import Fraction as F

YEARS = (2025, 2026)
STANDARD, FLOOR = {2025: F(1005), 2026: F(1032)}, {2025: F(0), 2026: F(189)}
SSI1, SSI2 = {2025: F(967), 2026: F(994)}, {2025: F(1450), 2026: F(1491)}
MAP = {1: F(355), 2: F(574)}
usd = lambda x: F(round(x * 100), 100)


def person(age, accounts=(0,), ss=0, wages=0):
    """accounts: up to three balances; ss: Social Security a month; wages: a year."""
    return dict(age=age, accounts=tuple(usd(a) for a in accounts), ss=F(ss), wages=F(wages))


def co(year, kind, people, tie="single", decree=False, entered=True, home="same", note=""):
    """tie: single, couple, siblings. decree: a legal separation, entered or not. home: same or apart."""
    return dict(place="CO", year=year, kind=kind, people=list(people), tie=tie, decree=decree, entered=entered, home=home, note=note)


def oc(year, kind, people, cars=(), debt_entered=True, equity=None, exempt=None, early=False, note=""):
    """cars: (value, loan) of each. equity, exempt: what the home entered there, if anything. early: vehicle entries stand for the year before only."""
    return dict(place="OC", year=year, kind=kind, people=list(people), cars=[(usd(v), usd(l)) for v, l in cars], debt_entered=debt_entered,
                equity=None if equity is None else usd(equity), exempt=None if exempt is None else usd(exempt), early=early, note=note)


own = lambda p: sum(p["accounts"], F(0))


def grant_co(h, mode):
    """Old Age Pension of the home in a month."""
    y, ps = h["year"], h["people"]; std = STANDARD[y]
    couple = h["tie"] == "couple"; decree = h["decree"] and (h["entered"] or mode == "law")
    together = couple and not (decree and mode != "main")  # main doesn't read the decree
    old = [p["age"] >= 65 for p in ps]; joint = couple and all(old) and h["home"] == "same"
    total = sum(own(p) for p in ps)
    ok = []
    for p in ps:
        if mode == "main": fine = own(p) <= (3000 if joint else 2000)
        elif together: fine = total < 3000
        elif mode == "law" or decree: fine = own(p) < 2000
        else: fine = own(p) <= 2000
        ok.append(fine and p["age"] >= 60)
    ssi = [F(0)] * len(ps)
    for i, p in enumerate(ps):
        if not old[i]: continue
        if joint:
            if total <= 3000: ssi[i] = max(SSI2[y] - max(sum(q["ss"] for q in ps) - 20, F(0)), F(0)) / 2
        elif (total <= 3000) if couple else own(p) <= 2000:
            ssi[i] = max(SSI1[y] - max(p["ss"] - 20, F(0)), F(0))
    split = couple and not (decree and mode == "law")  # the model splits the $20 although a decree is entered
    d = F(10) if split else F(20)
    income = []
    for i, p in enumerate(ps):
        u, w = p["ss"], usd(p["wages"] / 12)
        rest = max(d - u - ssi[i], F(0)) if not (ssi[i] and not u) else F(0)
        income.append(u - min(d, u) + max(w - 65 - rest, F(0)) / 2)
    out = F(0)
    for i, p in enumerate(ps):
        if not ok[i]: continue
        deemed = F(0)
        if together:
            j = 1 - i; q = ps[j]; t = income[j] + ssi[j]
            if not (t <= std and (ssi[j] > 0 or (ok[j] and std - t > 0))):
                deemed = max(usd(q["wages"] / 12) - 65, F(0)) / 2 + max(q["ss"] + ssi[j] - std, F(0))
        g = std - ssi[i] - income[i] - deemed
        if g <= 0: continue
        g = max(g, FLOOR[y])
        out += usd(g) if ssi[i] else math.floor(g)
    return out


def grant_oc(h, mode):
    """General Relief of the home in a month."""
    ps = h["people"]; cash = sum(own(p) for p in ps); value, loans = sum((v for v, _ in h["cars"]), F(0)), sum((l for _, l in h["cars"]), F(0))
    if mode == "main": vehicles = max(value - 4650, F(0))
    elif mode == "law":
        net = [max(v - l, F(0)) for v, l in h["cars"]]
        vehicles = sum(net) - max([n for n in net if n <= 4650] or [F(0)])
    else:
        equity = h["equity"] if h["equity"] else max(value - (loans if h["debt_entered"] else 0), F(0))
        one = equity if h["exempt"] is None else h["exempt"]
        vehicles = equity - (min(one, equity) if one <= 4650 else 0)
    if cash + vehicles > 1000: return F(0)
    income = sum((p["wages"] / 12 * F(4, 5) for p in ps), F(0))
    return max(MAP[len(ps)] - income, F(0))


hand = lambda h, mode: float(12 * (grant_co if h["place"] == "CO" else grant_oc)(h, mode))


def savings(r, most=5000):
    """Up to three accounts that add to a skewed total."""
    if r.random() < .12: return (0,)
    total = round(r.triangular(0, most, most * .25), 2); k = r.choice((1, 1, 1, 2, 3)); cuts = sorted(round(r.uniform(0, total), 2) for _ in range(k - 1))
    return tuple(round(b - a, 2) for a, b in zip([0, *cuts], [*cuts, total]))


def ordinary_co(year, count, seed):
    r = random.Random(f"co{seed}{year}"); out = []
    benefit = lambda age: r.choice((0, 0, 600, 750, 900, 1000, 1400)) if age >= 62 else 0
    while len(out) < count:
        x = r.random()
        if x < .47:
            age = r.randint(60, 84); w = r.choice((0, 0, 0, 0, 6000, 12000)) if age < 65 else 0
            out.append(co(year, "single", [person(age, savings(r), 0 if w else benefit(age), w)]))
        elif x < .69: a, b = r.randint(60, 64), r.randint(60, 64); out.append(co(year, "couple 60 to 64", [person(a, savings(r), benefit(a)), person(b, savings(r), benefit(b))], "couple"))
        elif x < .81: a = r.randint(60, 64); out.append(co(year, "one under 60", [person(a, savings(r), benefit(a)), person(r.randint(45, 59), savings(r), 0, r.choice((0, 0, 36000, 48000)))], "couple"))
        elif x < .95: a, b = r.randint(65, 84), r.randint(65, 84); out.append(co(year, "couple from 65", [person(a, savings(r), benefit(a)), person(b, savings(r), benefit(b))], "couple"))
        else: out.append(co(year, "siblings", [person(r.randint(60, 64), savings(r)), person(r.randint(60, 64), savings(r))], "siblings"))
    return out


def ordinary_oc(year, count, seed):
    r = random.Random(f"oc{seed}{year}"); out = []
    while len(out) < count:
        n = 1 if r.random() < .8 else 2; cars = []
        x = r.random()
        for _ in range(0 if x < .3 else 1 if x < .9 else 2):
            v = r.randrange(500, 15001, 100); cars.append((v, round(v * r.uniform(.2, 1.1), -1) if r.random() < 1 / 3 else 0))
        entered = r.random() < .6
        net = [max(v - l, 0) for v, l in cars]; best = max([q for q in net if q <= 4650] or [0])
        people = [person(r.randint(21, 63), savings(r, 1500), 0, r.choice((0, 0, 0, 1800, 3600))) for _ in range(n)]
        out.append(oc(year, f"{len(cars)} car" + ("s" if len(cars) != 1 else ""), people, cars, entered, exempt=best if len(cars) == 2 and r.random() < .2 else None))
    return out


def rare():
    """Decrees, couples who live apart, two cars with the exempt one entered, an entered equity."""
    r = random.Random("rare10639"); out = []
    for year in YEARS:
        for i in range(30):
            a, w = r.randint(60, 64), r.choice((0, 0, 36000)); ps = [person(a, savings(r, 3000), r.choice((0, 600, 900)) if a >= 62 else 0), person(r.randint(50, 63), savings(r), 0, w)]
            out.append(co(year, "decree", ps, "couple", True, i % 3 != 2, "apart" if i % 2 else "same"))
        for i in range(30): out.append(co(year, "apart, no decree", [person(r.randint(60, 64), savings(r, 3000)), person(r.randint(50, 64), savings(r, 3000), 0, 0)], "couple", home="apart"))
        for i in range(30):
            cars = [(r.randrange(500, 6001, 50), 0), (r.randrange(300, 3001, 50), 0)]; best = max([v for v, _ in cars if v <= 4650] or [0])
            out.append(oc(year, "two cars, exempt one entered", [person(r.randint(21, 63), savings(r, 900))], cars, exempt=best))
        for i in range(15):
            v = r.randrange(3000, 15001, 100); l = round(v * r.uniform(.2, 1.1), -1)
            out.append(oc(year, "equity entered", [person(r.randint(21, 63), savings(r, 900))], [(v, l)], False, equity=max(v - l, 0)))
    return out


def early():
    """Vehicle entries made for 2025 and read for 2026: the commit that takes the index off moves these and nothing else."""
    r = random.Random("early10639"); out = []
    for i in range(150):
        first, second = r.randrange(500, 4651, 10), r.randrange(100, 1501, 10); first, second = max(first, second), min(first, second)
        out.append(oc(2026, "entered for 2025 only", [person(r.randint(21, 63), (0,))], [(first, 0), (second, 0)], exempt=first, early=True))
    return out


def limits():
    c = F(1, 100); out = []; P = person
    for y in YEARS:
        for name, d in (("a cent below", -c), ("at", F(0)), ("a cent above", c)):
            out += [(f"{y} CO single 62, three accounts, {name} $2,000", co(y, "limit", [P(62, (F("1157.81"), F("285.17"), F("557.02") + d))])),
                    (f"{y} CO single 62, one account, {name} $2,000", co(y, "limit", [P(62, (2000 + d,))])),
                    (f"{y} CO single 70, {name} $2,000", co(y, "limit", [P(70, (2000 + d,))])),
                    (f"{y} CO couple 62 and 62, {name} $3,000 together", co(y, "limit", [P(62, (F("1499.99"),)), P(62, (F("1500.01") + d,))], "couple")),
                    (f"{y} CO couple 62 and 55, {name} $3,000 together", co(y, "limit", [P(62, (F("1800.5"),)), P(55, (F("1199.5") + d,))], "couple")),
                    (f"{y} CO couple 70 and 70, {name} $3,000 together", co(y, "limit", [P(70, (F("2215.81"),)), P(70, (F("784.19") + d,))], "couple")),
                    (f"{y} CO decree entered, client {name} $2,000", co(y, "limit", [P(62, (2000 + d,)), P(55, (2500,))], "couple", True, True, "apart")),
                    (f"{y} OC one car, {name} $4,650", oc(y, "limit", [P(40)], [(4650 + d, 0)])),
                    (f"{y} OC car of $12,000, net value {name} $4,650", oc(y, "limit", [P(40)], [(12000, 7350 - d)])),
                    (f"{y} OC cash {name} $1,000, no car", oc(y, "limit", [P(40, (F("8.87"), F("693.71"), F("297.42") + d))])),
                    (f"{y} OC cars of $4,650 and $100, the first entered, cash {name} $900", oc(y, "limit", [P(40, (900 + d,))], [(4650, 0), (100, 0)], exempt=4650))]
    return out


def named():
    P = person; one = lambda *cars, **k: oc(2026, "named", [P(40)], cars, **k)
    return [("CO couple 62 and 62, $1,800 each", co(2026, "named", [P(62, (1800,)), P(62, (1800,))], "couple")),
            ("CO client 62 with $2,500, spouse 55 with $200", co(2026, "named", [P(62, (2500,)), P(55, (200,))], "couple")),
            ("CO couple 70 and 70, $1,600 each", co(2026, "named", [P(70, (1600,)), P(70, (1600,))], "couple")),
            ("CO couple 62 and 62, $1,000 each", co(2026, "named", [P(62, (1000,)), P(62, (1000,))], "couple")),
            ("CO client 62 with $1,500, spouse 55 with $36,000 of wages and $2,000, decree entered", co(2026, "named", [P(62, (1500,)), P(55, (2000,), 0, 36000)], "couple", True, True, "apart")),
            ("the same, decree not entered", co(2026, "named", [P(62, (1500,)), P(55, (2000,), 0, 36000)], "couple", True, False, "apart")),
            ("CO client 62 with $600 of Social Security, decree entered", co(2026, "named", [P(62, (1500,), 600), P(55, (2000,))], "couple", True, True, "apart")),
            ("CO widow 72, $1,500, Social Security of $900", co(2026, "named", [P(72, (1500,), 900)])),
            ("CO single 62 with $2,000.00", co(2026, "named", [P(62, (2000,))])),
            ("OC car of $12,000 with a loan of $9,000", one((12000, 9000))),
            ("OC car of $5,000, no loan", one((5000, 0))),
            ("OC couple 50 and 48, car of $3,000, $400 of cash", oc(2026, "named", [P(50, (400,)), P(48)], [(3000, 0)])),
            ("OC cars of $4,000 and $900", one((4000, 0), (900, 0))),
            ("the same, $4,000 entered as the exempt one", one((4000, 0), (900, 0), exempt=4000)),
            ("OC cars of $2,450 and $2,450", one((2450, 0), (2450, 0))),
            ("OC car of $5,000 with a loan of $1,000, not entered", one((5000, 1000), debt_entered=False)),
            ("the same, loan entered", one((5000, 1000))),
            ("OC car of $5,000 with a loan of $5,000, only an equity of $0 entered", one((5000, 5000), debt_entered=False, equity=0)),
            ("OC cars of $4,600 and $300, the first entered, all for 2025 only", one((4600, 0), (300, 0), exempt=4600, early=True)),
            ("OC cars of $4,600 and $300, the first entered", one((4600, 0), (300, 0), exempt=4600)),
            ("OC cars of $4,650 and $100, the first entered, all for 2025 only", one((4650, 0), (100, 0), exempt=4650, early=True))]


def neighbour(h, i):
    """A second household that enters everything the change reads: a decree, wages, large balances; a loan, an equity, an exempt vehicle."""
    if h["place"] == "CO": return co(h["year"], "neighbour", [person(61, (1700, 800), 0), person(58, (2900,), 0, 40000)], "couple", True, True, "apart" if i % 2 else "same")
    return oc(h["year"], "neighbour", [person(33, (700,)), person(35, (20,), 0, 2400)], [(9000, 5000), (800, 0)], equity=4800 if i % 2 else 0, exempt=4000, early=h["early"])


def sets():
    out = {}
    for y in YEARS: out[f"ordinary Colorado {y}"], out[f"ordinary Orange County {y}"] = ordinary_co(y, 250, 1), ordinary_oc(y, 250, 1)
    out["rare"], out["vehicles entered for 2025 only"] = rare(), early()
    out["limits"], out["named"] = [h for _, h in limits()], [h for _, h in named()]
    return out


# Sums of two stored balances at a limit in tests that the change only rounds: random splits, and the answer (at most the limit passes).
SPLITS = (("TX", 2025, 14470, "msp_asset_eligible"), ("CT", 2025, 2400, "ct_ssp_resource_eligible"), ("OH", 2026, 3000, "meets_ssi_resource_test"))


def splits():
    r = random.Random("splits10639"); out = []
    for state, year, limit, name in SPLITS:
        for d in (-1, 0, 1):
            for _ in range(60): a = r.randint(1, limit * 100 - 1); out.append((state, year, name, d, a / 100, (limit * 100 + d - a) / 100))
    return out


STATES = ("CA", "CT", "GA", "IA", "IL", "IN", "MN", "MO", "MS", "NH", "NY", "TN", "TX", "VA", "WA", "WI")


def elsewhere():
    """Ordinary homes in other states, by net income only: (state, year, adults (age, balances, wages, Social Security a year), children, car)."""
    r = random.Random("elsewhere10639"); out = []
    for i in range(240):
        old = r.random() < .5; n = r.choice((1, 1, 2)); kids = [] if old else [r.randint(1, 16) for _ in range(r.choice((0, 1, 1, 2)))]
        adults = [(r.randint(65, 85), savings(r, 9000), 0, r.choice((0, 7200, 10800, 14400))) if old else (r.randint(22, 60), savings(r, 6000), r.choice((0, 0, 9000, 18000, 30000, 60000)), 0) for _ in range(n)]
        out.append((STATES[i % 16], 2025 + i // 16 % 2, adults, kids, r.choice((0, 3000, 6000, 12000))))
    return out
