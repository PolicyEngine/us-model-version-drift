"""Made-up Illinois homes of 2026: the facts, the entries written from them, and whether the entries settle the first birth."""
import itertools
import random

SEED, N, GAP = 13499, 1500, 12
KINDS = [("one parent", 30), ("couple, joint children", 18), ("stepfamily", 18), ("relative raises the children", 12), ("own children and a relative's child", 14), ("three generations", 8)]


def first_birth(r):
    return r.choice([r.randint(14, 19), r.randint(17, 24), r.randint(20, 38)])


def younger(r, oldest, n):
    ages = [oldest]
    while len(ages) < n and ages[-1] > 0:
        ages.append(max(0, ages[-1] - r.choice([1, 2, 2, 3, 4, 6])))
        if ages[-1] == ages[-2]:
            break
    return ages


def draw(i):
    r = random.Random(f"{SEED}-{i}")
    kind = r.choices([k for k, _ in KINDS], [w for _, w in KINDS])[0]
    n = r.choice([1, 2, 2, 3, 3, 4])
    kids = younger(r, r.randint(0, 17), n)
    adults, parents = [], []  # adults: (age, role); parents: for each child the rows of its parents at home
    if kind == "one parent":
        adults = [(first_birth(r) + kids[0], "HEAD")]
        parents = [{0} for _ in kids]
    elif kind == "couple, joint children":
        a, b = first_birth(r) + kids[0], first_birth(r) + kids[0]
        adults = [(a, "HEAD"), (b, "SPOUSE")]
        parents = [{0, 1} for _ in kids]
    elif kind == "stepfamily":
        # The oldest children are one adult's, the youngest joint or the other's.
        owner = r.randint(0, 1)
        cut = r.randint(1, len(kids))
        rest = r.choice([{0, 1}, {1 - owner}])
        parents = [{owner} if k < cut else set(rest) for k in range(len(kids))]
        ages = [0, 0]
        ages[owner] = first_birth(r) + kids[0]
        ages[1 - owner] = first_birth(r) + kids[cut] if cut < len(kids) else r.randint(19, 60)
        adults = [(max(18, ages[0]), "HEAD"), (max(18, ages[1]), "SPOUSE")]
    elif kind == "relative raises the children":
        couple = r.random() < 0.35
        low = 18 if r.random() < 0.4 else max(18, kids[0] + 15)
        adults = [(r.randint(low, 66), "HEAD")] + ([(r.randint(low, 66), "SPOUSE")] if couple else [])
        parents = [set() for _ in kids]
    elif kind == "own children and a relative's child":
        parents = [{0} for _ in kids]
        adults = [(first_birth(r) + kids[0], "HEAD")]
        other = r.randint(0, 17)
        kids = kids + [other]
        parents.append(set())
    else:
        daughter = r.randint(14, 17)
        baby = r.randint(0, daughter - 14)
        adults = [(first_birth(r) + daughter, "HEAD")]
        kids, parents = [daughter, baby], [{0}, {1}]
    adults = [(max(a, 18), role) for a, role in adults]
    people = [{"age": a, "role": role, "of": set()} for a, role in adults] + [{"age": k, "role": "DEPENDENT", "of": set(p)} for k, p in zip(kids, parents)]
    order = list(range(len(adults), len(people)))
    n_adults = len(adults)
    absent = [100 + i for i in range(20)]
    for c in order:
        people[c]["absent"] = [absent.pop() for _ in range(2 - len(people[c]["of"]))]
    # Full siblings share the absent parent: the same missing parent for children with the same parents at home.
    shared = {}
    for c in order:
        key = tuple(sorted(people[c]["of"]))
        if key and r.random() < 0.7:
            people[c]["absent"] = shared.setdefault(key, people[c]["absent"])
    # What the household enters.
    ids = r.choices(["none", "oldest names the absent parent", "partly", "all"], [20, 35, 30, 15])[0]
    count = r.choices(["none", "every adult", "head only"], [45, 40, 15])[0]
    answer = r.choices(["none", "those who aren't parents", "every adult"], [60, 25, 15])[0]
    entries = [{} for _ in people]
    oldest = max(order, key=lambda c: people[c]["age"])
    for c in order:
        p = people[c]
        named = []
        if ids == "all":
            named = sorted(p["of"]) + p["absent"]
        elif ids == "partly":
            named = [x for x in sorted(p["of"]) if r.random() < 0.45] + [x for x in p["absent"] if r.random() < 0.45]
        elif ids == "oldest names the absent parent" and c == oldest:
            named = p["absent"][:1]
        r.shuffle(named)
        entries[c]["ids"] = named[:2]
    own = [sum(a in people[c]["of"] for c in order) for a in range(len(people))]
    for a in range(n_adults):
        if count == "every adult" or (count == "head only" and a == 0):
            entries[a]["count"] = own[a]
        if answer == "every adult" or (answer != "none" and not own[a]):
            entries[a]["is_parent"] = own[a] > 0
    size = len(people)
    wages = round((15_960 + 5_680 * (size - 1)) * r.uniform(0.3, 2.3))
    right = any(own[a] and people[a]["age"] - max(people[c]["age"] for c in order if a in people[c]["of"]) < 20 for a in range(len(people)))
    return {"i": i, "kind": kind, "people": people, "entries": entries, "wages": wages, "right": right, "how": (ids, count, answer), "adults": n_adults}


def settled(home, website):
    """Whether every parentage that fits the entries gives the same factor."""
    people, entries = home["people"], home["entries"]
    order = [c for c, p in enumerate(people) if p["role"] == "DEPENDENT"]
    options = []
    for c in order:
        could = [a for a in range(len(people)) if a != c and people[a]["age"] - people[c]["age"] >= GAP]
        ids = entries[c].get("ids", [])
        named = {x for x in ids if x < 100}
        room = 2 - len(set(ids))
        rest = [a for a in could if a not in named]
        options.append([named | set(more) for k in range(room + 1) for more in itertools.combinations(rest, k)])
    seen = set()
    for world in itertools.product(*options):
        fits = True
        for a, e in enumerate(entries):
            mine = sum(a in p for p in world)
            if "count" in e and not (website and e["count"] == 0) and mine != e["count"]:
                fits = False
            if e.get("is_parent") is False and mine:
                fits = False
            if e.get("is_parent") is True and not mine:
                fits = False
        if fits:
            seen.add(any(any(a in p for p in world) and people[a]["age"] - max(people[c]["age"] for c, p in zip(order, world) if a in p) < 20 for a in range(len(people))))
            if len(seen) > 1:
                return False
    assert home["right"] in seen, home
    return True


def situation(homes, website):
    y = "2026"
    s = {k: {} for k in ("people", "tax_units", "families", "spm_units", "households", "marital_units")}
    for h in homes:
        names = [f"h{h['i']}p{k}" for k in range(len(h["people"]))]
        base = 1000 * (h["i"] + 1)
        for k, (p, e) in enumerate(zip(h["people"], h["entries"])):
            d = {"age": p["age"], "person_id": base + k, "tax_unit_role_input": p["role"], "employment_income": h["wages"] if k == 0 else 0}
            for slot, x in enumerate(e.get("ids", []), 1):
                d[f"parent_{slot}_id"] = base + x
            if "count" in e:
                d["own_children_in_household"] = e["count"]
            if "is_parent" in e:
                d["is_parent"] = e["is_parent"]
            if website:
                for name in ("own_children_in_household", "parent_1_id", "parent_2_id"):
                    d.setdefault(name, 0)
            s["people"][names[k]] = {name: {y: x} for name, x in d.items()}
        key = f"h{h['i']}"
        for plural in ("tax_units", "families"):
            s[plural][key] = {"members": names}
        s["spm_units"][key] = {"members": names, "il_tanf": {y: 0}}
        s["households"][key] = {"members": names, "state_code": {y: "IL"}}
        couple = names[: h["adults"]]
        s["marital_units"][key] = {"members": couple}
        for n in names[h["adults"] :]:
            s["marital_units"][n] = {"members": [n]}
    return s
