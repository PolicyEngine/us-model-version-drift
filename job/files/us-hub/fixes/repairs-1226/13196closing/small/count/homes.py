"""Made-up Delaware homes and the lawful TANF grant for October 2026, worked out from the manual without the model.

Amounts: the state's table for October 2026 to September 2027 and the State Plan for 2026 to 2029, PDF page 12.
Rules: DSSM 3027.1, 3028.1, 3028.2, 4004.2, 4004.6, 4005.3, 4006(4), 4007, 4008.
"""
import itertools
import random
from fractions import Fraction as Fr

PAY = {1: 241, 2: 324, 3: 405, 4: 488, 5: 570, 6: 652, 7: 734, 8: 817}
NEED = {1: 998, 2: 1353, 3: 1708, 4: 2063, 5: 2418, 6: 2773, 7: 3128, 8: 3483}
GROSS = {1: 1846, 2: 2503, 3: 3160, 4: 3817, 5: 4473, 6: 5130, 7: 5787, 8: 6444}


def grant(size, wages, unearned, care, recipient):
    """wages: list of (this month's wages, month of the disregard), one for each earner whose wages count."""
    if not size:
        return 0
    wages = [(Fr(str(w)), m) for w, m in wages]
    unearned, care = Fr(str(unearned)), Fr(str(care))
    if sum(w for w, _ in wages) + unearned >= GROSS[size]:
        return None
    countable = Fr(0)
    for w, m in wages:
        left = max(w - 90, 0)
        left = max(left - (30 if m <= 12 else 0), 0)
        countable += left * (Fr(2, 3) if m <= 4 else 1)
    countable = max(countable - care, 0) + unearned
    if recipient:
        if countable >= NEED[size]:
            return None
    elif max(sum(max(w - 90, 0) for w, _ in wages) - care, 0) + unearned >= PAY[size]:
        return None
    amount = min(Fr(NEED[size] - countable) / 2, PAY[size])
    return int(amount) if amount >= 10 else 0


def is_child(p):
    return p["kind"] == "child" and (p["age"] < 18 or (p["age"] == 18 and p["school"] == "full"))


def month_now(p):
    """The month of the disregard in October by DSSM 4004.2, from the month in September and the true wages then."""
    m = p.get("month")
    if m is None:
        return 1
    if m <= 4 and p["wages9"] <= 90:  # low wages, or the job had ended
        return 1
    return m + 1


def lawful_unit(home):
    """The people in the unit when the manual leaves one possibility, else None."""
    if any(p["kind"] in ("stepparent", "grandparent") for p in home["people"]):
        return None
    units = []
    result = lawful(home, units)
    return units[0] if result is not False and len(units) == 1 and units[0] else None


def lawful(home, keep=None):
    """The set of lawful results: a grant, 0 for a recipient below $10, None for nobody eligible. False: the manual leaves it open."""
    people = {p["key"]: p for p in home["people"]}
    kids = [p for p in home["people"] if is_child(p)]
    inside = [p for p in kids if not p["ssi"]]
    relatives = [p["key"] for p in home["people"] if p["kind"] in ("grandparent", "aunt") and not p["ssi"]]
    units = []
    if not inside:
        if len(kids) != 1:
            return False if kids else {None}
        parents = [k for k in kids[0]["parents"] if k in people and not people[k]["ssi"]]
        if len(parents) > 1:
            return False  # DSSM 3028.2(6) depends on incapacity or unemployment
        units = [{k} for k in parents + relatives] or [set()]
    else:
        group = set(inside[0]["parents"])
        rest = inside[1:]
        while True:
            more = [p for p in rest if group & set(p["parents"])]
            if not more:
                break
            for p in more:
                group |= set(p["parents"])
                rest.remove(p)
        if rest:
            return False  # children of two families: two units
        base = {p["key"] for p in inside} | {k for k in group if k in people and not people[k]["ssi"]}
        units = [base]
        has_parent = any(k in people and not people[k]["ssi"] for k in group)
        for k in relatives:
            if people[k]["kind"] == "grandparent" or not has_parent:
                units.append(base | {k})
    if keep is not None:
        keep.extend(units)
    results = set()
    for unit in units:
        members = [people[k] for k in sorted(unit)]
        wages = [(p["wages"], month_now(p)) for p in members if p["wages"] and not is_child(p)]
        unearned = sum(p["unearned"] for p in members)
        care = sum(min(p["paid"], 200 if p["age"] < 2 else 175) for p in members if is_child(p))
        for p in home["people"]:
            if p["kind"] == "stepparent" and not p["ssi"] and p["spouse"] in people:
                # DSSM 4005.3
                unearned += max(Fr(str(max(p["wages"] - 90, 0))) + Fr(str(p["unearned"])) - NEED[1], 0)
        results.add(grant(len(unit), wages, float(unearned) if not isinstance(unearned, Fr) else unearned, care, home["enrolled"]))
    return results


def person(key, kind, age, parents=(), **more):
    p = dict(key=key, kind=kind, age=age, parents=tuple(parents), wages=0, wages9=0, month=None, entered9=True, unearned=0,
             ssi=0, school="", charge=0, paid=0, spouse=None, own_return=False)
    p.update(more)
    return p


def some_wages(r, enrolled, low=0.45):
    x = r.random()
    if x < low:
        return 0
    if enrolled:
        return r.randrange(100, 3600)
    return r.randrange(20, 760) if x < 0.88 else r.randrange(760, 3000)


def draw(r, which):
    enrolled = which == 3 or r.random() < 0.5
    people = []
    x = r.random()
    shape = "three" if x < (0.10 if which in (1, 2) else 0.05 if which == 3 else 0) else "relative" if x < 0.15 and which != 4 else "parent"
    if which == 4 and x < 0.08:
        shape = "relative"
    if shape == "three":  # a grandmother, a young parent and a baby
        gm = r.randrange(36, 56)
        mother = r.randrange(18, 25)
        baby = r.randrange(0, min(mother - 15, 5))
        if r.random() < 0.05:  # less than 15 years between them, which is rare
            baby = mother - r.randrange(12, 15)
        people.append(person("p", "grandparent", max(gm, mother + 16)))
        people.append(person("m", "parent", mother, ["p", "away9"]))
        fathers = ["away1"]
        if r.random() < 0.3:
            people.append(person("f", "parent", r.randrange(18, 30), ["away7", "away8"], own_return=r.random() < 0.7))
            fathers = ["f"]
        people.append(person("c1", "child", baby, ["m", *fathers]))
    elif shape == "relative":  # an aunt or a grandparent cares for a child whose parents live elsewhere
        kind = r.choice(["aunt", "grandparent"])
        age = r.randrange(30, 50) if kind == "aunt" else r.randrange(45, 72)
        people.append(person("p", kind, age, ["g", "away5"] if kind == "aunt" else ()))
        for n in range(r.choice([1, 1, 2])):
            people.append(person(f"c{n + 1}", "child", r.randrange(0, 18), ["away1", "away2"]))
        if kind == "aunt" and r.random() < 0.5:
            people.append(person("g", "grandparent", age + r.randrange(18, 34), own_return=True))
        elif kind == "aunt" and r.random() < 0.3:
            people.append(person("q", "partner", age + r.randrange(-8, 9), own_return=True))
    else:
        p = r.randrange(24, 56)
        x = r.random()
        kinds = {1: (0.40, 0.55, 0.70, 0.93, 0.95), 2: (0.36, 0.55, 0.74, 0.86, 0.87), 3: (0.40, 0.56, 0.72, 0.90, 0.92), 4: (0.25, 0.42, 0.59, 0.74, 0.755)}[which]
        second = ["", "parent", "partner", "married", "stepparent", "aunt"][sum(x >= k for k in kinds)]
        q = max(p + r.randrange(-9, 10), 21)
        ages = sorted(r.randrange(max(0, p - 42), min(18, p - 15)) for _ in range(r.choice([1, 1, 2, 2, 3])))
        if r.random() < 0.004 and p < 32:
            ages[-1] = max(p - r.randrange(12, 15), 0) if p - 14 < 18 else ages[-1]
        joint = [a for a in ages if a <= q - 16]
        if second in ("parent", "married") and not joint:
            q = max(q, ages[0] + 16 + r.randrange(0, 8))
            joint = [a for a in ages if a <= q - 16]
        all_joint = r.random() < 0.75
        people.append(person("p", "parent", p, ["g", "away5"]))
        if second:
            kind = {"parent": "parent", "married": "parent", "partner": "partner", "stepparent": "stepparent", "aunt": "aunt"}[second]
            wed = second in ("married", "stepparent")
            people.append(person("q", kind, q, ["g", "away5"] if kind == "aunt" else ["away7", "away8"], spouse="p" if wed else None, own_return=not wed and r.random() < 0.9))
            if wed:
                people[0]["spouse"] = "q"
        for n, a in enumerate(ages):
            other = "q" if second in ("parent", "married") and a <= q - 16 and (all_joint or a == ages[0]) else "away1"
            people.append(person(f"c{n + 1}", "child", a, ["p", other]))
        if r.random() < {1: 0.30, 2: 0.45, 3: 0.40, 4: 0.30}[which] and p >= 34:
            left = r.random()
            people.append(person("h", "child", 18, ["p", "away1"], school="" if left < 0.75 else "full" if left < 0.93 else "part"))
        if r.random() < {1: 0.05, 2: 0.5, 3: 0.2, 4: 0.05}[which] and p >= 35:
            people.append(person("j", "child", r.randrange(19, min(31, p - 15)), ["p", "away1"], own_return=r.random() < 0.5))
        if r.random() < (0.12 if which != 4 else 0.08):
            people.append(person("g", "grandparent", max(p + r.randrange(18, 34), 45), own_return=True))
    for x in people:
        minor = is_child(x)
        if x["kind"] == "child" and minor:
            if r.random() < (0.45 if which == 4 else 0.14):
                x["ssi"] = r.choice([300, 700, 994])
            if r.random() < 0.10:
                x["unearned"] = r.randrange(50, 700, 10)
            if x["age"] >= 15 and r.random() < 0.15:
                x["wages"] = r.randrange(50, 900)
        elif x["key"] == "g" and x["age"] >= 62:
            x["ssi"] = r.choice([0, 0, 300, 700])
            x["unearned"] = r.randrange(100, 900, 10) if r.random() < 0.6 else 0
        else:
            if r.random() < 0.07:
                x["ssi"] = r.choice([300, 700, 994])
            x["wages"] = some_wages(r, enrolled, 0.35 if x["key"] == "p" else 0.5) if not x["ssi"] else r.choice([0, 0, 0, r.randrange(50, 600)])
            if x["kind"] == "child" and x["wages"] and r.random() < 0.6:
                x["wages"] = r.randrange(200, 2600)
            if r.random() < 0.08:
                x["unearned"] = r.randrange(50, 700, 10)
    kids = [x for x in people if is_child(x) and x["age"] < 13]
    care = "none"
    if kids and r.random() < (0.75 if which == 4 else 0.22):
        care = "each" if which == 4 or r.random() < 0.5 else "total"
        part = r.random() < 0.4
        for x in kids:
            if r.random() < 0.75:
                yearly = r.randrange(300, 4800) if r.random() < 0.4 else r.randrange(30000, 480000) / 100
                x["charge"] = yearly
                x["paid"] = Fr(str(yearly)) / 12 * (Fr(r.randrange(0, 11), 10) if part else 1)
    if which == 3:
        for x in people:
            if x["wages"] and not is_child(x):
                x["month"] = r.randrange(1, 13) if r.random() < 0.35 else r.randrange(1, 5)
                y = r.random()
                x["wages9"] = r.randrange(1, 91) if y < 0.4 else 0 if y < 0.55 else x["wages"]
                x["entered9"] = not (0.55 <= y < 0.62)
            elif x["wages"]:
                x["wages9"] = x["wages"]
    x = r.random()
    entries = "ids" if x < 0.3 else "one id" if x < 0.45 else "counts" if x < 0.6 else "one count" if x < 0.72 else "none"
    if which == 4 and entries not in ("ids",) and r.random() < 0.6:
        entries = "ids"
    if r.random() < 0.02:
        entries = "unit"
    return dict(set=which, people=people, enrolled=enrolled, entries=entries, care=care, marital=r.random() >= 0.12,
                partner_entry=r.random() < 0.2, sept=which == 3)


def draws(seed=13196, sizes=((1, 6000), (2, 4000), (3, 4000), (4, 4000))):
    r = random.Random(seed)
    return [draw(r, which) for which, n in sizes for _ in range(n)]


SEEDS = (13196, 1, 2, 3)


def all_draws():
    """The 18,000 homes of the first seed, then three more draws of 18,000 for rarer kinds."""
    return [dict(h, batch=n) for n, seed in enumerate(SEEDS) for h in draws(seed)]


def all_head_start():
    return [dict(h, batch=n) for n, seed in enumerate((1002, 11, 12)) for h in head_start_homes(seed)]


def head_start_homes(seed=1002, n=3000):
    """On TANF in December 2026, a child of 3 or 4, wages near a limit, no SSI, no SNAP."""
    r = random.Random(seed)
    homes = []
    while len(homes) < n:
        p = r.randrange(24, 50)
        second = r.choice(["", "", "parent", "parent", "partner", "partner", "aunt"])
        q = max(p + r.randrange(-8, 9), 21)
        ages = [r.choice([3, 4])] + [r.randrange(0, min(18, p - 15)) for _ in range(r.choice([0, 0, 1, 2]))]
        people = [person("p", "parent", p, ["g", "away5"])]
        if second:
            people.append(person("q", second, q, ["g", "away5"] if second == "aunt" else ["away7", "away8"], own_return=True))
        for i, a in enumerate(ages):
            people.append(person(f"c{i + 1}", "child", a, ["p", "q" if second == "parent" and a <= q - 16 else "away1"]))
        if second == "parent" and not any("q" in x["parents"] for x in people):
            continue
        if p >= 34 and r.random() < 0.5:
            people.append(person("h", "child", 18, ["p", "away1"], wages=r.choice([0, 0, r.randrange(300, 2000)])))
        size = r.randrange(2, 6)
        target = NEED[size] + r.randrange(-40, 25)
        people[0]["wages"] = int(Fr(target) * 3 / 2) + 120 + r.randrange(-3, 4)
        x = r.random()
        entries = "ids" if x < 0.3 else "counts" if x < 0.5 else "one count" if x < 0.65 else "one id" if x < 0.75 else "none"
        homes.append(dict(set=5, people=people, enrolled=True, entries=entries, care="none", marital=True, partner_entry=r.random() < 0.2, sept=False))
    return homes


def show(home):
    words = []
    for p in home["people"]:
        t = f"{p['key']}:{p['kind']}{p['age']}"
        if p["parents"] and p["kind"] != "aunt":
            t += "(" + ",".join(k for k in p["parents"] if not k.startswith("away")) + ")"
        for k, n in (("wages", "w"), ("unearned", "u"), ("ssi", "ssi"), ("charge", "charge")):
            if p[k]:
                t += f" {n}{float(p[k]):g}"
        if p["charge"]:
            t += f" paid{float(p['paid']):.2f}"
        if p["month"]:
            t += f" m{p['month']} sep{p['wages9'] if p['entered9'] else 'blank'}"
        if p["school"]:
            t += " " + p["school"]
        if p["spouse"]:
            t += " wed"
        if p["own_return"]:
            t += " own"
        words.append(t)
    return f"set{home['set']} {'R' if home['enrolled'] else 'A'} entries={home['entries']} care={home['care']}{'' if home['marital'] else ' no-marital'}{' partner-entry' if home['partner_entry'] else ''} | " + "; ".join(words)


def by_hand():
    """Known households, worked out by hand."""
    f = lambda **k: dict(dict(set=0, enrolled=False, entries="none", care="none", marital=True, partner_entry=False, sept=False), **k)
    A = person("p", "parent", 40, ["g", "away5"])
    kid = lambda key, age, other="away1", **k: person(key, "child", age, ["p", other], **k)
    checks = [
        (f(people=[A, kid("c1", 10), kid("h", 18)]), {324}),
        (f(people=[dict(A, wages=450), person("q", "partner", 38), kid("c1", 10), kid("h", 18, wages=1000)]), {None}),
        (f(people=[dict(A, wages=450), person("q", "parent", 38), kid("c1", 10, "q"), kid("h", 18, wages=1000)]), {405}),
        (f(enrolled=True, people=[A, person("q", "partner", 38, wages=2241), kid("c1", 10), kid("h", 18)]), {324}),
        (f(enrolled=True, people=[A, person("q", "parent", 38, wages=2241), kid("c1", 10, "q"), kid("h", 18)]), {147}),
        (f(people=[dict(A, spouse="q"), person("q", "stepparent", 42, wages=500, spouse="p"), kid("c1", 10), kid("h", 18)]), {324}),
        (f(enrolled=True, people=[dict(A, wages=1500, wages9=75, month=4), kid("c1", 6)]), {216}),
        (f(enrolled=True, people=[dict(A, wages=1500, wages9=1500, month=4), kid("c1", 6)]), {None}),
        (f(enrolled=True, people=[dict(A, wages=2151, wages9=90, month=4), kid("c1", 10), kid("h", 18)]), {None}),
        (f(enrolled=True, people=[dict(A, wages=2151, wages9=90, month=4), kid("c1", 10), kid("h", 18, school="full")]), {177}),
        (f(people=[A, kid("c1", 10, ssi=700)]), {241}),
        (f(enrolled=True, people=[dict(A, wages=1500), kid("c1", 10, ssi=700, charge=2100, paid=175), kid("c2", 6)]), {216}),
        (f(people=[dict(A, wages=413.99), kid("c1", 10), kid("h", 18)]), {324}),
        (f(people=[dict(A, wages=414), kid("c1", 10), kid("h", 18)]), {None}),
        (f(people=[person("p", "aunt", 38, ["g", "away5"]), person("g", "grandparent", 65, ssi=700), person("c1", "child", 10, ["away1", "away2"])]), {241, 324}),
        (f(enrolled=True, people=[dict(A, wages=2670), kid("c1", 4)]), {None}),
        (f(enrolled=True, people=[dict(A, wages=2670), person("q", "parent", 38), kid("c1", 4, "q")]), {0}),
        (f(people=[person("p", "grandparent", 45), person("m", "parent", 18, ["p", "away9"], wages=1000), person("c1", "child", 1, ["m", "away1"])]), {None}),
    ]
    return checks


def check_by_hand():
    checks = by_hand()
    for n, (home, want) in enumerate(checks):
        got = lawful(home)
        assert got == want, (n, got, want, show(home))
    return len(checks)


if __name__ == "__main__":
    print("hand households right:", check_by_hand())
