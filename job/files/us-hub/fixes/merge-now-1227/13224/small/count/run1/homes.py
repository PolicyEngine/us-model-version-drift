"""homes.py <out.json>: made-up Florida homes for 2025 and 2026, run in the tree of one commit. The same seed gives the same homes at every commit.
Each home runs among homes of its own kind, and once more with a second household before it: a parent and a child who have an SPM unit each, with ids."""
import json, random, sys

STD = {1: 180, 2: 241, 3: 303, 4: 364, 5: 426, 6: 487}
person = lambda age, **k: {**dict(age=age, child=0, school=0, ssi=0, wages=0, support=0, savings=[0, 0, 0], rent=0, wed=0, unit=0, role=""), **k}


def some_savings(r, P):
    """Whole cents. A third of the homes have none, a third have some of any size, a third stand close to the limit."""
    third = r.random()
    if third < 0.33:
        return
    total = r.choice([r.randint(0, 400000), r.randint(1000, 150000)]) if third < 0.66 else 200000 + r.choice([-100, -1, 0, 0, 1, 100, 50000])
    holders = [p for p in P if not p["child"]] + ([p for p in P if p["child"]] if r.random() < 0.3 else [])
    parts = r.randint(1, 3)
    cuts = sorted(r.randint(0, total) for _ in range(parts - 1))
    for a, b in zip([0, *cuts], [*cuts, total]):
        p, k = r.choice(holders), r.randrange(3)
        p["savings"][k] = round(p["savings"][k] + (b - a) / 100, 2)


def some_wages(r, size):
    if r.random() < 0.4:
        return 0
    s = STD[min(max(size, 1), 6)]
    if r.random() < 0.5:
        return max(r.choice([90, 200, s + 90, 2 * (s - 10) + 200]) + r.choice([-1, 0, 1]), 0)
    return r.choice([60, 120, 260, 340, 425, 540, 700, 950, 1300, 1800])


def family(r, kind):
    two = r.random() < 0.4
    wed = int(two and r.random() < 0.6)
    P = [person(r.randint(26, 44), role="parent", wed=wed) for _ in range(1 + two)]
    P += [person(r.randint(0, min(p["age"] for p in P) - 18 if min(p["age"] for p in P) < 35 else 17), child=1, role="child") for _ in range(r.choice([1, 1, 2, 2, 3]))]
    if kind == "SSI":
        for p in r.sample(P, r.choice([1, 1, 2]) if len(P) > 2 else 1):
            p["ssi"] = 1
    if kind == "grown child or student":
        for p in P[:1 + two]:
            p["age"] = r.randint(39, 48)
        P.append(person(r.randint(20, 24), child=1, role="grown child") if r.random() < 0.6 else person(19, child=1, school=1, role="student of 19"))
        if r.random() < 0.4:
            P[-1]["wages"] = r.choice([300, 800, 1200])
    for p in P:
        if p["role"] == "parent":
            p["wages"] = some_wages(r, sum(1 for q in P if not q["ssi"]))
        if p["role"] == "child" and r.random() < 0.15:
            p["support"] = r.choice([25, 62, 110, 190, 260])
    if r.random() < 0.9:
        P[0]["rent"] = r.choice([800, 800, 800, 30, 50, 51])
    some_savings(r, P)
    return P


def draw(seed):
    r = random.Random(seed)
    H = []
    for part, kind, ids, number in (("ordinary", "", 0, 320), ("ordinary, with ids", "", 1, 100), ("somebody on SSI", "SSI", 0, 60), ("somebody on SSI, with ids", "SSI", 1, 60),
                                    ("grown child or student of 19, with ids", "grown child or student", 1, 60), ("two SPM units, with ids", "split", 1, 100)):
        for k in range(number):
            P = family(r, r.choice(["", "", "SSI"]) if kind == "split" else kind)
            if kind == "split":
                children = [p for p in P if p["child"]]
                for p in r.sample(children, r.randint(1, len(children))):
                    p["unit"] = 1
            H.append(dict(id=f"{part}/{k}", part=part, ids=ids, people=P, entered=None))
    for k in range(80):  # fractions of a cent, close to the limit
        P = family(r, "")
        for p in P:
            p["savings"] = [0, 0, 0]
        P[0]["savings"][0] = round(2000 + r.choice([-0.0101, -0.006, -0.004, -0.001, 0.001, 0.0021, 0.004, 0.0049, 0.0051, 0.006, 0.0101]), 4)
        for p in P:
            p["wages"] = 0 if r.random() < 0.7 else p["wages"]
        H.append(dict(id=f"fractions of a cent/{k}", part="fractions of a cent", ids=0, people=P, entered=None))
    return H


def named():
    H = []

    def add(name, *P, ids=0, entered=None):
        H.append(dict(id=name, part="named", ids=ids, people=json.loads(json.dumps(P)), entered=entered))

    p = person
    values = (1999.99, 1999.996, 2000, 2000.004, 2000.005, 2000.01)
    for v in values:
        add(f"parent 36 with ${v:,}, child 8", p(36, role="parent", rent=800, savings=[v, 0, 0]), p(8, child=1))
    for v in values:
        add(f"the same, ${v:,} entered for the SPM unit", p(36, role="parent", rent=800, savings=[v, 0, 0]), p(8, child=1), entered=v)
    for v in values:
        add(f"parent 36 | child 8, ids, the parent has ${v:,}", p(36, role="parent", rent=800, savings=[v, 0, 0]), p(8, child=1, unit=1), ids=1)
    for a, b in ((1000, 999.99), (1000, 1000), (1000, 1000.01), (1000, 1000.004)):
        add(f"parent 36 with ${a:,} | child 8 with ${b:,}, ids", p(36, role="parent", rent=800, savings=[a, 0, 0]), p(8, child=1, unit=1, savings=[b, 0, 0]), ids=1)
    for c in (535.27, 535.28, 535.29):
        add(f"parent 36 with $369.29, $1,095.43 and ${c} in three accounts, child 8", p(36, role="parent", rent=800, savings=[369.29, 1095.43, c]), p(8, child=1))
    for v in (1999.99, 2000, 2000.004, 2000.01):
        add(f"parent 36 on SSI with ${v:,}, child 8", p(36, role="parent", rent=800, ssi=1, savings=[v, 0, 0]), p(8, child=1))
    add("parents 36 and 34 with $1,000.004 and $1,000, child 8, $300 in wages", p(36, role="parent", rent=800, wed=1, wages=300, savings=[1000.004, 0, 0]), p(34, role="parent", wed=1, savings=[1000, 0, 0]), p(8, child=1))
    return H


SECOND = dict(ids=1, entered=None, people=[person(40, role="parent", rent=800), person(8, child=1, unit=1)])


def situation(homes, year):
    y, people = str(year), {}
    groups = {k: {} for k in ("households", "tax_units", "spm_units", "marital_units")}
    for name, h in homes:
        parents = [i for i, p in enumerate(h["people"]) if p["role"] == "parent"]
        for i, p in enumerate(h["people"]):
            who = f"{name}#{i}"
            d = {"age": {y: p["age"]}, "is_in_secondary_school": {y: bool(p["school"])}, "is_full_time_student": {y: bool(p["school"])}}
            if p["ssi"]: d["receives_ssi"] = {f"{y}-{m:02d}": True for m in range(1, 13)}
            if p["wages"]: d["employment_income_before_lsr"] = {y: p["wages"] * 12}
            if p["support"]: d["child_support_received"] = {y: p["support"] * 12}
            if p["rent"]: d["pre_subsidy_rent"] = {y: p["rent"] * 12}
            if h["entered"] is None:
                for key, v in zip(("bank_account_assets", "stock_assets", "bond_assets"), p["savings"]):
                    if v: d[key] = {y: v}
            if h["ids"]:
                d["person_id"] = {y: i + 1}
                if p["child"]:
                    for slot, q in enumerate(parents):
                        d[f"parent_{slot + 1}_id"] = {y: q + 1}
            people[who] = d
            for key, g in (("households", ""), ("tax_units", ""), ("spm_units", p["unit"]), ("marital_units", "w" if p["wed"] else i)):
                groups[key].setdefault(f"{name}#{key[0]}{g}", {"members": []})["members"].append(who)
        groups["households"][f"{name}#h"]["state_code"] = {y: "FL"}
        if h["entered"] is not None:
            groups["spm_units"][f"{name}#s0"]["spm_unit_cash_assets"] = {y: h["entered"]}
    return {"people": people, **groups}


def pays(homes, year, second):
    """Dollars for the whole year of each home, month by month."""
    from policyengine_us import Simulation

    rows = []
    for k, h in enumerate(homes):
        if second:
            rows.append((f"x{k}", SECOND))
        rows.append((f"h{k}", h))
    S = situation(rows, year)
    sim = Simulation(situation=S)
    total = {}
    for m in range(1, 13):
        amounts = sim.calculate("fl_tca", f"{year}-{m:02d}")
        assert len(amounts) == len(S["spm_units"])
        for unit, a in zip(S["spm_units"], amounts):
            home = unit.split("#")[0]
            total[home] = total.get(home, 0) + round(float(a), 2)
    if second:
        assert all(total[f"x{k}"] == total["x0"] for k in range(len(homes)))
    return [round(total[f"h{k}"], 2) for k in range(len(homes))]


if __name__ == "__main__":
    homes = named() + draw(13224711)
    singles = [h for h in homes if h["part"] == "named"] + [h for h in homes if h["part"] == "ordinary"][:80] + [h for h in homes if h["part"] == "fractions of a cent"][:20] + [h for h in homes if h["part"] == "two SPM units, with ids"][:20]
    # One simulation for each set of entries that have a formula (ids, savings of the SPM unit), and split homes apart from the others.
    out = {}
    for year in (2025, 2026):
        sets = {}
        for h in homes:
            sets.setdefault((h["ids"], h["entered"] is not None, any(p["unit"] for p in h["people"])), []).append(h)
        for some in sets.values():
            for start in range(0, len(some), 300):
                part = some[start:start + 300]
                for way in ("among", "among, second"):
                    for h, a in zip(part, pays(part, year, way == "among, second")):
                        out.setdefault(f"{h['id']}|{year}", {})[way] = a
        for h in singles:
            if year == 2025 and h["part"] != "named":
                continue
            out[f"{h['id']}|{year}"]["alone"] = pays([h], year, False)[0]
            out[f"{h['id']}|{year}"]["alone, second"] = pays([h], year, True)[0]
        print(year, len(homes), "homes in", len(sets), "sets,", len(singles), "of them alone too" if year == 2026 else "", flush=True)
    json.dump({"homes": homes, "out": out}, open(sys.argv[1], "w"))
