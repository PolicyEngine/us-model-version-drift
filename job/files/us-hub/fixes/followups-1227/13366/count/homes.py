"""Made-up homes for 2026, the same for every version. Ordinary amounts only."""
import calendar, random

STATES = ["TX", "OR", "GA", "FL", "OH", "PA", "NY", "IL", "NC", "MI", "RI", "WA"]
ENDS = [(2025, 10), (2025, 11), (2025, 12)] + [(2026, m) for m in range(1, 10)]


def end(r):
    y, m = r.choice(ENDS)
    return (y, m, r.randint(1, calendar.monthrange(y, m)[1]))


def part(r):
    x = r.random()
    if x < 0.5:
        return "all year", list(range(1, 13))
    if x < 0.85:
        a = r.randint(1, 12)
        b = r.randint(a, 12)
        return ("all year", list(range(1, 13))) if (a, b) == (1, 12) else ("some months", list(range(a, b + 1)))
    return "not at all", []


def mother(r, lo=19, hi=42, wages=None):
    kind, months = part(r)
    return dict(age=r.randint(lo, hi), wages=r.randrange(0, 50000, 100) if wages is None else wages, end=end(r), kind=kind, months=months)


def random_homes(n=1000):
    """A foster infant under six months and a mother with her own recent pregnancy. One in seven has an older child too, one in seven a second mother."""
    r, out = random.Random("wic-13366"), []
    for i in range(n):
        h = dict(state=r.choice(STATES), mothers=[mother(r)], infant=r.randrange(0, 50) / 100 * 0.98, child=None, foster=list(range(1, 13)))
        x = r.random()
        if x < 1 / 7:
            h["child"] = r.randint(1, 9)
        elif x < 2 / 7:
            h["mothers"].append(mother(r, 18, 24, r.choice([0, 0, r.randrange(1000, 20000, 100)])))
        out.append(h)
    return out


def placed(n=200):
    """Her own infant goes to foster care in the course of the year."""
    r, out = random.Random("wic-13366-placed"), []
    for i in range(n):
        m = mother(r)
        if m["kind"] == "not at all":
            m["kind"], m["months"] = "all year", list(range(1, 13))
        m["end"] = (m["end"][0], m["end"][1], m["end"][2]) if m["end"] < (2026, 1, 1) else (2025, 12, r.randint(1, 31))
        out.append(dict(state=r.choice(STATES), mothers=[m], infant=0.2, child=None, foster=list(range(r.randint(2, 12), 13))))
    return out


def controls(n=60):
    """Homes that the repair must leave alone when no date is entered."""
    r, out = random.Random("wic-13366-controls"), []
    for i in range(n):
        for kind in ("own infant, yes", "own infant, no entry", "foster infant, no entry", "foster infant, breastfeeding", "foster infant, pregnant", "no infant, yes", "foster infant of seven months, yes"):
            h = dict(state=r.choice(STATES), mothers=[mother(r)], infant=0.6 if "seven" in kind else 0.2, child=3 if "no infant" in kind else None, foster=[] if "own" in kind else list(range(1, 13)), control=kind)
            h["yes"] = "yes" in kind or kind.endswith(("breastfeeding", "pregnant"))
            if "no infant" in kind:
                h["infant"] = None
            out.append(h)
    return out
