"""1,500 made-up Alaska families: main, the change before the join, the joined change, and the law worked out apart from the model.
count.py draw FILE | count.py run TREE CORE FILE OUT | count.py compare FILE OUT_MAIN OUT_BEFORE OUT_JOINED"""
import collections, json, os, random, sys
from decimal import Decimal as Dec

N, SEED = 1500, 1150827
KIDS = {"lone1": 1, "lone2": 2, "lone3": 3, "couple1": 1, "couple2": 2, "unmarried": 1, "grandparent": 1, "grandparent_no_link": 1, "grandparent_idle": 1, "grown_child": 1}
# Posted schedules: first day, medians by size, band starts in percent, limit in percent.
OLD = [1, 9, 18, 26, 35, 43, 52, 61, 73]
SCHEDULES = [("2019-10-31", {2: "5676", 3: "7011.56", 4: "8347", 5: "9682.61"}, OLD, 85),
             ("2023-01-01", {2: "5897", 3: "7285", 4: "8673", 5: "10060"}, OLD, 85),
             ("2026-12-01", {2: "7290", 3: "9006", 4: "10721", 5: "12436"}, [1, 14, 26, 38, 50, 62, 74], 105)]
whole = lambda x: int(x + Dec("0.5"))


def schedule(day):
    return [s for s in SCHEDULES if s[0] <= day][-1]


def limit(day, size):
    s = schedule(day)
    return whole(Dec(s[1][size]) * s[3] / 100)


def copay(day, size, income):
    s = schedule(day)
    rate = sum(1 for b in s[2] if income >= whole(Dec(s[1][size]) * b / 100))
    return whole(Dec(income) * rate / 100)


def certifications(h):
    """The certification date in force in each month of the year, by the family's true income. None: not certified."""
    y, m, size, own = h["year"], h["month"], h["size"], h["income"]
    if h["path"] == "raise" and m > 1:
        first = f"{y-1}-{m:02}-01"
        if h["before"] <= limit(first, size):
            dates = []
            for i in range(1, 13):
                day = first if i < m else f"{y}-{m:02}-01"
                now = own[i - 1]
                if day == first:
                    # Up to 105% of the new median from December 2026, before it the limit of the certification.
                    top = max(limit(first, size), limit("2026-12-01", size)) if f"{y}-{i:02}" >= "2026-12" else limit(first, size)
                else:
                    top = limit(day, size)
                dates.append(day if now <= top else None)
            return dates
        return None  # drawn again
    dates = []
    for i in range(1, 13):
        day = f"{y}-{m:02}-01" if i >= m else f"{y-1}-{m:02}-01"
        now = own[i - 1]
        if h["path"] in ("steady", "raise") and now > limit(day, size):
            # Steady income above the older limit: the first possible certification is December 2026's.
            if f"{y}-{i:02}" >= "2026-12" and now <= limit("2026-12-01", size):
                day = f"{y if i == 12 else y-1}-12-01"
            else:
                day = None
        dates.append(day)
    return dates


def law(h):
    y, size, care = h["year"], h["size"], 800 * min(h["kids"], 2)
    total, own = [], h["income"]
    for i, day in enumerate(h["dates"], 1):
        if day is None:
            total.append(0); continue
        if h["path"] == "raise" and day < f"{y}-01-01":
            assessed = min(h["before"], own[i - 1])
        elif h["path"] == "dip":
            # A change of three months or less isn't worked. A longer one is, and a later raise isn't.
            s, k = h["dip"][:2]
            assessed = h["dip"][2] if k > 3 and i >= s else own[0]
        elif h["path"] == "student":
            assessed = 0
        else:
            assessed = own[i - 1]
        total.append(max(0, care - copay(day, size, assessed)))
    return total


def draw():
    r = random.Random(SEED); homes = []
    while len(homes) < N:
        h = {"kind": r.choices(list(KIDS), [28, 12, 5, 10, 7, 6, 16, 5, 6, 5])[0], "year": r.randint(2021, 2028), "month": r.randint(1, 12)}
        h["kids"] = KIDS[h["kind"]]
        two = h["kind"] in ("couple1", "couple2", "unmarried")
        h["size"] = h["kids"] + (2 if two else 1)
        h["wages"] = [r.randint(200, 9500)] + ([r.randint(200, 4000)] if two else [])
        h["relative"] = r.randint(300, 6000) if h["kind"] in ("grandparent", "grandparent_no_link") else r.randint(300, 900) if h["kind"] == "grown_child" else 0
        plain = h["kind"] in ("lone1", "lone2", "lone3")
        h["path"] = r.choices(["steady", "raise", "dip", "student"], [70, 18, 9 if plain else 0, 3 if plain else 0])[0]
        base = sum(h["wages"]); h["income"] = [base] * 12
        if h["path"] == "raise":
            h["before_wages"] = max(100, h["wages"][0] + r.randint(-2500, 2500)); h["before"] = base - h["wages"][0] + h["before_wages"]
        if h["path"] == "dip":
            h["month"] = 1
            s, k = r.randint(2, 7), r.randint(1, 6)
            low = max(100, int(base * r.uniform(0.2, 0.9)))
            h["dip"] = [s, k, low]; h["income"] = [low if s <= i < s + k else base for i in range(1, 13)]
            if base > limit(f"{h['year']}-01-01", h["size"]): continue
        if h["path"] == "student":
            h["month"] = 1; h["income"] = [0] + [base] * 11
            if base > limit(f"{h['year']}-01-01", h["size"]): continue
        h["dates"] = certifications(h)
        if h["dates"] is None: continue
        h["entry"] = "date" if h["path"] in ("dip", "student") else r.choices(["date", "none", "default"], [50, 40, 10])[0]
        h["law"] = law(h); homes.append(h)
    json.dump(homes, open(sys.argv[2], "w"))


def situation(homes, year, dated):
    s = {k: {} for k in ("people", "tax_units", "marital_units", "families", "spm_units", "households")}
    both = lambda v: {str(year): v, str(year - 1): v}
    months = [f"{year}-{i:02}" for i in range(1, 13)]
    for n, h in homes:
        two = len(h["wages"]) == 2; linked = h["kind"] != "grandparent_no_link"
        p1, p2 = f"p{n}", f"q{n}"; kids = [f"k{n}_{j}" for j in range(h["kids"])]; adults = [p1] + ([p2] if two else [])
        ids = {name: n * 10 + j + 1 for j, name in enumerate(adults + kids + [f"r{n}"])}
        for a, w in zip(adults, h["wages"]):
            before = h.get("before_wages", w) if a == p1 else w
            s["people"][a] = {"person_id": both(ids[a]), "age": both(34), "employment_income": {str(year): w * 12, str(year - 1): before * 12}}
        if h["path"] == "student": s["people"][p1]["is_full_time_student"] = both(True)
        for j, k in enumerate(kids):
            s["people"][k] = {"person_id": both(ids[k]), "age": both([4, 5, 14][j])}
            if linked:
                s["people"][k]["parent_1_id"] = both(ids[p1])
                if two: s["people"][k]["parent_2_id"] = both(ids[p2])
        others = []
        if h["kind"].startswith("grandparent") or h["kind"] == "grown_child":
            o = f"r{n}"; others = [o]
            s["people"][o] = {"person_id": both(ids[o]), "age": both(20 if h["kind"] == "grown_child" else 58), "employment_income": both(h["relative"] * 12)}
            if h["kind"] == "grown_child": s["people"][o]["parent_1_id"] = both(ids[p1])
        everyone = adults + kids + others
        joint = h["kind"].startswith("couple")
        s["tax_units"][f"t{n}"] = {"members": (adults if joint else [p1]) + kids}
        if two and not joint: s["tax_units"][f"u{n}"] = {"members": [p2]}
        if others: s["tax_units"][f"v{n}"] = {"members": others}
        if joint: s["marital_units"][f"m{n}"] = {"members": adults}
        else:
            for a in adults: s["marital_units"][f"m{a}"] = {"members": [a]}
        for k in kids + others: s["marital_units"][f"m{k}"] = {"members": [k]}
        s["families"][f"f{n}"] = {"members": everyone}
        unit = {"members": everyone, "spm_unit_pre_subsidy_childcare_expenses": both(9600 * min(h["kids"], 2))}
        if h["path"] in ("dip", "student"): unit["ak_ccap_countable_income"] = dict(zip(months, h["income"]))
        if dated and h["entry"] == "date":
            unit["ak_ccap_certification_start_date"] = {m: d for m, d in zip(months, h["dates"]) if d}
        if dated and h["entry"] == "default": unit["ak_ccap_certification_start_date"] = {str(year): "9999-12-31"}
        s["spm_units"][f"s{n}"] = unit
        s["households"][f"h{n}"] = {"members": everyone, "state_code": both("AK"), "county_str": both("ANCHORAGE_MUNICIPALITY_AK")}
    return s, months


def run():
    tree, core, file, target = sys.argv[2:6]
    sys.path[:0] = [core, tree]; os.chdir(tree)
    from policyengine_us import Simulation
    from policyengine_us.system import system
    dated = "ak_ccap_certification_start_date" in system.variables
    homes = json.load(open(file)); got = [None] * len(homes)
    for year in sorted({h["year"] for h in homes}):
        mine = [(n, h) for n, h in enumerate(homes) if h["year"] == year]
        s, months = situation(mine, year, dated); sim = Simulation(situation=s)
        rows = [sim.calculate("ak_ccap", m) for m in months]
        for j, (n, h) in enumerate(mine): got[n] = [round(float(r[j]), 2) for r in rows]
        print(tree, year, len(mine), flush=True)
    json.dump(got, open(target, "w"))


def compare():
    homes = json.load(open(sys.argv[2])); main, before, joined = (json.load(open(f)) for f in sys.argv[3:6])
    tot = lambda rows: round(sum(rows), 2)
    def table(name, a, b):
        c = collections.Counter(); size = collections.Counter(); top = {}; kinds = collections.defaultdict(collections.Counter)
        for n, h in enumerate(homes):
            l, x, y = sum(h["law"]), tot(a[n]), tot(b[n]); d = round(abs(y - l) - abs(x - l), 2)
            w = "same" if abs(x - y) < 0.01 else "rounding" if abs(d) <= 6.01 else "nearer" if d < 0 else "further"
            c[w] += 1; size[w] += abs(d)
            if w in ("nearer", "further"):
                kinds[w][(h["kind"], h["path"], h["entry"])] += 1
                if abs(d) > top.get(w, (0,))[0]: top[w] = (abs(d), n)
        print(f"## {name}:", dict(c), "| dollars", {k: round(v) for k, v in size.items()}, "| largest", {k: (v[0], brief(v[1])) for k, v in top.items()})
        print("   further by kind:", dict(kinds["further"].most_common(40)))
    def brief(n):
        h = homes[n]
        extra = f" before {h['before']}" if h["path"] == "raise" else f" dip {h['dip']}" if h["path"] == "dip" else ""
        return (f"{n} {h['year']} {h['kind']} {h['path']} entry={h['entry']} month {h['month']} own {h['income'][-1]}{extra} relative {h['relative']} size {h['size']}: "
                f"main {tot(main[n])} before {tot(before[n])} joined {tot(joined[n])} law {sum(h['law'])}")
    table("main -> joined", main, joined); table("before the join -> joined", before, joined); table("main -> before the join", main, before)
    for name, a in (("main", main), ("before the join", before), ("joined", joined)):
        errors = [abs(tot(a[n]) - sum(h["law"])) for n, h in enumerate(homes)]
        print(f"## {name}: right to $6.01 a year in {sum(e <= 6.01 for e in errors)} of {len(homes)}, errors add up to {round(sum(errors))}")
    print("## the joined change against the law, by kind, history and entry of the date: (right, too high, too low)")
    groups = collections.defaultdict(lambda: [0, 0, 0]); examples = {}
    for n, h in enumerate(homes):
        d = tot(joined[n]) - sum(h["law"]); g = (h["kind"], h["path"], h["entry"], "to Nov 2026" if h["year"] < 2026 else str(h["year"]))
        groups[g][0 if abs(d) <= 6.01 else 1 if d > 0 else 2] += 1
        if abs(d) > 6.01 and (g not in examples or abs(d) > examples[g][0]): examples[g] = (abs(d), n)
    for g, v in sorted(groups.items()):
        if v[1] or v[2]: print("  ", *g, v, "| largest:", brief(examples[g][1]))
    clean = [n for n, h in enumerate(homes) if h["entry"] == "date" and h["kind"] not in ("grandparent_no_link", "grown_child")]
    wrong = [n for n in clean if any(abs(a - b) > 0.51 for a, b in zip(joined[n], homes[n]["law"]))]
    print(f"## date entered and parents linked: {len(clean)} homes, a month off by more than 50 cents in {len(wrong)}")
    for n in wrong[:60]: print("  ", brief(n), "joined", joined[n], "law", homes[n]["law"])
    print("## further than main, at most 200")
    rows = sorted(((round(abs(tot(joined[n]) - sum(h["law"])) - abs(tot(main[n]) - sum(h["law"])), 2), n) for n, h in enumerate(homes)), reverse=True)
    for d, n in rows[:200]:
        if d > 6.01: print("  ", d, brief(n))
    print("## where the two sides of the join both move a home: main, before the join, joined, law (first 40)")
    shown = 0
    for n, h in enumerate(homes):
        if h["relative"] and len({tot(main[n]), tot(before[n]), tot(joined[n])}) == 3 and shown < 40: print("  ", brief(n)); shown += 1


{"draw": draw, "run": run, "compare": compare}[sys.argv[1]]()
