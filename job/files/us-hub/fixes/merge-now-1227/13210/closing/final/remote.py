"""On a GitHub runner: Kentucky SNAP on main, with this change and by hand formulas. Prints counts and at most 200 rows."""
import copy, json, math, os, pathlib, random, re, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
WORK = pathlib.Path(os.environ["SIMWORK"])
MAIN = (WORK / "base").read_text().split()[0]
trees = {}
OLD = "38491cd79c687dcc10f4e6de4877649cbbf083bd"
for name in ("now", "main", "old"):
    tree = trees[name] = f"/w/sim-{name}"
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", OLD if name == "old" else MAIN]).returncode: break
        time.sleep(20)
    subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
    if name == "now":
        subprocess.run(["git", "-C", tree, "apply", "--index", str(WORK / "change.patch")], check=True)
        have = subprocess.run(["git", "-C", tree, "write-tree"], capture_output=True, text=True).stdout.strip()
        assert have == (WORK / "tree.txt").read_text().split()[0], "another tree"
        print("now: commit", (WORK / "head").read_text().split()[0], "tree", have, flush=True)

start = lambda t: f"import os, sys\nsys.path[:0] = [{CORE!r}, {t!r}]\nos.chdir({t!r})\n"
c = subprocess.run([sys.executable, "-I", "-B", "-c", start(trees["now"]) + f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={trees['now']}', 'policyengine_us/tests/erdc_formulas/test_check_formulas.py']))"], capture_output=True, text=True)
print("##### FORMULA CHECK rc", c.returncode); print(c.stdout[-5000:], flush=True)

def run(tree, job, tag):
    pathlib.Path(f"/w/{tag}.in.json").write_text(json.dumps(job)); t = time.time()
    code = subprocess.run([sys.executable, "-I", "-B", str(WORK / "sim_child.py"), CORE, trees[tree], f"/w/{tag}.in.json", f"/w/{tag}.out.json"]).returncode
    print(f"{tag}: rc {code}, {time.time() - t:.0f} s", flush=True)
    return json.load(open(f"/w/{tag}.out.json"))

ENTRY = "has_snap_qualifying_energy_assistance"
# fiscal year: largest allotment by size, standard deduction to 3 and for 4, cap, heating, basic, telephone, least
A = {2024: ([291, 535, 766, 973], 198, 208, 672, 452, 395, 66, 23), 2025: ([292, 536, 768, 975], 204, 217, 712, 378, 322, 62, 23),
     2026: ([298, 546, 785, 994], 209, 223, 744, 388, 331, 64, 24), 2027: ([306, 562, 808, 1023], 217, 229, 769, 402, 343, 66, 25)}
HEATS = dict(electricity="pre_subsidy_electricity_expense", gas="gas_expense", propane="bottled_gas_expense", oil="fuel_oil_expense", wood="wood_expense", coal="coal_expense", other="other_heating_fuel_expense")
NAMES = HEATS | dict(water="water_expense", sewage="sewage_expense", trash="trash_expense", cooking="cooking_fuel_expense", phone="phone_expense")

def law(h, y, m):
    """The regulation. h: counted = members who can get SNAP, everybody = all who share the bills, special = an older or disabled member who counts."""
    top, s3, s4, cap, sua, lua, phone, least = A[y + 1 if m > 9 else y]
    n = h["counted"]; b = {k: v for k, v in h["bills"].items() if v > 0}
    income = h["wage"] * .8 + h["benefit"] - (s3 if n < 4 else s4)
    part = n / h["everybody"]  # MS 2930(B); 7 CFR 273.11(d)(1) when the household and the student share the costs
    named = h["rent"] * (part if h.get("nostatus") else 1)
    if h["heats"] or (h["help"][m - 1] and (h["special"] or y * 12 + m < 2026 * 12 + 7)): costs = named + sua
    else:
        kinds = ("electricity" in b) + bool({"water", "sewage"} & set(b)) + ("trash" in b) + bool({"gas", "propane", "oil", "wood", "coal", "other", "cooking"} & set(b)) + ("phone" in b)
        if kinds > 1: costs = named + lua
        elif set(b) == {"phone"}: costs = named + phone
        else: costs = named + sum(b.values()) * part
    over = max(0, round(costs, 2) - income / 2)
    if not h["special"]: over = min(over, cap)
    net = math.floor(max(0, income - over) + .5 + 1e-7)
    return max(top[n - 1] - math.ceil(net * 3 / 10 - 1e-9), least if n < 3 else 0)

def home(kind, r):
    p, w, s, kids = [], 0, 0, 0
    if kind == "worker": w = r.randrange(950, 1601, 5); p = [dict(age=r.randint(25, 57), weekly_hours_worked_before_lsr=40, employment_income=12 * w)]
    if kind == "older renter": s = r.randrange(1040, 1231, 5); p = [dict(age=r.randint(66, 88), weekly_hours_worked_before_lsr=0, social_security_retirement=12 * s)]
    if kind == "disabled person": s = r.randrange(1040, 1231, 5); p = [dict(age=r.randint(25, 58), weekly_hours_worked_before_lsr=0, social_security_disability=12 * s)]
    if kind == "parent and children": kids = r.randint(1, 3); w = r.randrange(1500, 2701, 5); p = [dict(age=r.randint(26, 50), weekly_hours_worked_before_lsr=40, employment_income=12 * w)] + [dict(age=r.randint(2, 15)) for _ in range(kids)]
    if kind == "couple": w = r.randrange(400, 901, 5); s = r.randrange(1040, 1231, 5); p = [dict(age=r.randint(26, 57), weekly_hours_worked_before_lsr=40, employment_income=12 * w), dict(age=r.randint(66, 80), weekly_hours_worked_before_lsr=0, social_security_retirement=12 * s)]
    if kind == "partner without status": w = r.randrange(950, 1601, 5); p = [dict(age=r.randint(26, 57), weekly_hours_worked_before_lsr=40, employment_income=12 * w), dict(age=r.randint(25, 55), weekly_hours_worked_before_lsr=0, immigration_status="UNDOCUMENTED")]
    if kind == "partner without status and children":
        kids = r.randint(1, 2); w = r.randrange(1500, 2301, 5); p = [dict(age=r.randint(26, 50), weekly_hours_worked_before_lsr=40, employment_income=12 * w), dict(age=r.randint(25, 50), weekly_hours_worked_before_lsr=0, immigration_status="UNDOCUMENTED")] + [dict(age=r.randint(2, 15)) for _ in range(kids)]
    if kind == "parent and student": w = r.randrange(950, 1601, 5); p = [dict(age=r.randint(41, 57), weekly_hours_worked_before_lsr=40, employment_income=12 * w), dict(age=r.randint(19, 21), weekly_hours_worked_before_lsr=0, is_full_time_college_student=True)]
    out = kind in ("partner without status", "partner without status and children", "parent and student")
    return dict(kind=kind, people=p, wage=w, benefit=s, everybody=len(p), counted=len(p) - out, special=kind in ("older renter", "disabled person", "couple"), nostatus="without status" in kind)

KINDS = ["worker", "older renter", "disabled person", "parent and children", "couple"] * 3 + ["partner without status", "partner without status and children", "parent and student"] * 2
def draw(r):
    h = home(r.choice(KINDS), r); rent = r.choice([r.randrange(60, 420, 7) + .5, r.randrange(300, 1200, 11) + .25, float(r.randrange(300, 1200, 10))])
    h["people"][0]["rent"] = round(12 * rent, 2); h["rent"] = rent
    names = r.choice(["", "water", "sewage", "water sewage", "water sewage", "trash", "cooking", "phone", "water trash", "water phone", "sewage phone", "FUEL", "FUEL", "FUEL", "FUEL", "FUEL water", "FUEL water sewage", "FUEL phone"])
    big = r.random() < .3; b = {}
    for k in names.split():
        fuel = k == "FUEL"; k = r.choice(list(HEATS)) if fuel else k
        b[k] = round(r.uniform(200, 900), 2) if big and k != "phone" else round(r.uniform(6, 150), 2)
        b[k] = round(round(b[k] * 12, 2) / 12, 6)
    fuel = [k for k in b if k in HEATS]; heats = bool(fuel) and r.random() < .4
    way = r.choice(["no", "no", "no", "yes", "from", "until"]); at = r.randint(2, 11)
    help_ = [dict(no=False, yes=True).get(way, m >= at if way == "from" else m < at) for m in range(1, 13)]
    said = r.choice(["both"] * 6 + ["heating", "cooling", "neither"]) if fuel else "neither"
    entry = r.choice(["twelve months"] * 8 + ["nothing", "one month missing", "months to June", "January only"])
    return h | dict(bills=b, fuel=fuel, heats=heats, help=help_, said=said, entry=entry, gap=r.randint(1, 12), heating_type=heats and r.random() < .3)

TYPE = dict(electricity="ELECTRICITY", gas="NATURAL_GAS", propane="PROPANE", oil="FUEL_OIL", wood="WOOD", coal="COAL", other="OTHER")
def situation(homes, y, entry=True):
    s = {k: {} for k in ("people", "tax_units", "marital_units", "families", "spm_units", "households")}
    for i, h in enumerate(homes):
        ids = [f"p{i}x{j}" for j in range(len(h["people"]))]
        for k, p in zip(ids, h["people"]): s["people"][k] = {n: {str(y): v} for n, v in p.items()}
        married = "without status" in h["kind"] or h["kind"] == "couple" or h.get("married")
        s["tax_units"][f"t{i}"] = {"members": ids}
        for pair in ([ids[:2]] + [[k] for k in ids[2:]] if married else [[k] for k in ids]): s["marital_units"][f"m{pair[0]}"] = {"members": pair}
        s["families"][f"f{i}"] = {"members": ids}
        u = {"members": ids} | {NAMES[k]: {str(y): round(12 * v, 2)} for k, v in h["bills"].items()}
        if h["said"] in ("both", "heating"): u["has_heating_expense"] = {str(y): h["heats"]}
        if h["said"] in ("both", "cooling"): u["has_cooling_expense"] = {str(y): False}
        if h.get("heating_type"): u["heating_type"] = {str(y): TYPE[h["fuel"][0]]}
        if entry and h["entry"] != "nothing":
            if h["entry"] == "the year": u[ENTRY] = {str(y): h["help"][0]}
            else:
                keep = {"one month missing": lambda m: m != h["gap"], "months to June": lambda m: m < 7, "January only": lambda m: m == 1}.get(h["entry"], lambda m: True)
                u[ENTRY] = {f"{y}-{m:02d}": h["help"][m - 1] for m in range(1, 13) if keep(m)}
        s["spm_units"][f"s{i}"] = u; s["households"][f"h{i}"] = {"members": ids, "state_code": {str(y): h.get("state", "KY")}}
    return s

eq = lambda p, q: all(abs(a - b) < .02 for a, b in zip(p, q))
def count(title, homes, a, b, show=60):
    four, group, rows, worst = {}, {}, [], {}
    for y in homes:
        for i, h in enumerate(homes[y]):
            n, o = [[row[i] for row in t[str(y)]["snap"]] for t in (a, b)]; c = [law(h, y, m) for m in range(1, 13)]
            full = h["entry"] in ("twelve months", "the year") and (not h["fuel"] or h["said"] == "both")
            v = "right in both" if eq(n, c) and eq(o, c) else "right only now" if eq(n, c) else "right only on main" if eq(o, c) else "right in neither"
            who = ("home with a partner without status" if "without status" in h["kind"] else "home with a student" if "student" in h["kind"] else "others") + (", all entries" if full else ", an entry missing")
            month = any(abs(p - q) > abs(k - q) + .02 for p, k, q in zip(n, o, c)); year = abs(sum(n) - sum(c)) - abs(sum(o) - sum(c))
            g = group.setdefault(who, {"homes": 0}); g["homes"] += 1; g[v] = g.get(v, 0) + 1; four[v] = four.get(v, 0) + 1
            if month: g["further in a month"] = g.get("further in a month", 0) + 1
            if year > .05: g["further over the year"] = g.get("further over the year", 0) + 1; g["most further in a year"] = max(g.get("most further in a year", 0), round(year, 2))
            if not eq(n, o): g["moves"] = g.get("moves", 0) + 1
            if month or year > .05 or (full and not eq(n, c) and "without status" not in h["kind"]):
                rows.append((year, y, i, h["kind"], len(h["people"]), "wage", h["wage"], "benefit", h["benefit"], "rent", h["rent"], h["bills"], "heats", h["heats"], h["said"], h["entry"], "".join("ny"[x] for x in h["help"]), "MAIN", o, "NOW", n, "LAW", c))
    print("#####", title); print(json.dumps(four)); [print("  ", k, json.dumps(group[k])) for k in sorted(group)]
    rows.sort(key=lambda t: -t[0]); print("rows further from the law, or not right with all entries:", len(rows))
    for t in rows[:show]: print("  ", t)
    sys.stdout.flush()

def bills(h):
    b = {k for k, v in h["bills"].items() if v > 0}
    if h["heats"]: return "a bill that heats"
    if not b: return "no bill"
    if b == {"phone"}: return "telephone alone"
    if b == {"water", "sewage"}: return "water and sewage alone"
    if len(b) == 1: return "one fuel bill that doesn't heat" if h["fuel"] else "one bill for water, sewage, trash or cooking"
    return "two or more bills from the list"
def kinds(homes, a, b):
    move, stay = {}, {}
    for y in homes:
        for i, h in enumerate(homes[y]):
            if h.get("nostatus"): continue
            n, o = [sum(row[i] for row in t[str(y)]["snap"]) for t in (a, b)]; c = sum(law(h, y, m) for m in range(1, 13))
            full = h["entry"] in ("twelve months", "the year") and (not h["fuel"] or h["said"] == "both")
            if full:
                k = bills(h), "never" if not any(h["help"]) else "all year" if all(h["help"]) else "part of the year"
                g = move.setdefault(k, dict(homes=0, moves=0, rise=0, fall=0)); g["homes"] += 1; d = round(n - o, 2)
                if abs(d) > .02: g["moves"] += 1; g["rise"] = max(g["rise"], d); g["fall"] = min(g["fall"], d)
            else:
                g = stay.setdefault(bills(h), dict(right=0, little=0, most_little=0, much=0, most_much=0)); d = round(o - c, 2)
                if abs(d) < .1: g["right"] += 1
                elif d < 0: g["little"] += 1; g["most_little"] = max(g["most_little"], -d)
                else: g["much"] += 1; g["most_much"] = max(g["most_much"], d)
    print("   WHO MOVES (all entries, no member without status)"); [print("    ", k, move[k]) for k in sorted(move)]
    print("   AN ENTRY MISSING, main's yearly amount against the law"); [print("    ", k, stay[k]) for k in sorted(stay)]
    sys.stdout.flush()

r = random.Random(271227); YEARS, EACH = (2024, 2025, 2026), 800
homes = {y: [draw(r) for _ in range(EACH)] for y in YEARS}
job = lambda hs, e: {str(y): dict(situation=situation(hs[y], y, e), year=y, variables=["snap", "snap_expense_counted_share"]) for y in hs}
a, b = run("now", job(homes, True), "one-now"), run("main", job(homes, False), "one-main")
count("DRAW 1: 2,400 homes, entries by month", homes, a, b); kinds(homes, a, b)
for kind in sorted({h["kind"] for y in YEARS for h in homes[y]}):
    print("   share the model counts:", kind, sorted({(h["everybody"], round(x, 4)) for y in YEARS for h, x in zip(homes[y], a[str(y)]["snap_expense_counted_share"][5]) if h["kind"] == kind}))
# The same homes, but one with the same answer in all months may give it for the year.
some = {y: [h | (dict(entry="the year") if h["entry"] == "twelve months" and len(set(h["help"])) == 1 and i % 2 else {}) for i, h in enumerate(homes[y]) if "without status" not in h["kind"]] for y in YEARS}
a, b = run("now", job(some, True), "two-now"), run("main", job(some, False), "two-main")
count("DRAW 2: homes without a member who has no status; some enter the year, some the months, some only a part", some, a, b, 40)
last = lambda h: h | dict(entry="January only")
beside = {y: [last(h) if i % 3 == 0 else h | (dict(entry="the year") if len(set(h["help"])) == 1 else dict(entry="twelve months")) for i, h in enumerate(some[y])] for y in YEARS}
a, b = run("now", job(beside, True), "three-now"), run("main", job(beside, False), "three-main")
count("DRAW 3: the same homes, a third with January alone beside neighbors with the year or twelve months", beside, a, b, 40)

# Single households, each alone in its run unless the name says otherwise.
def one(age, wage=0, ss=0, rent=0, **k):
    p = dict(age=age, weekly_hours_worked_before_lsr=40 if wage else 0, rent=round(12 * rent, 2)) | ({"employment_income": 12 * wage} if wage else {}) | ({"social_security_retirement": 12 * ss} if ss else {})
    return dict(kind="", people=[p], wage=wage, benefit=ss, rent=rent, everybody=1, counted=1, special=age >= 60, bills={}, fuel=[], heats=False, help=[False] * 12, said="neither", entry="twelve months", gap=0) | k
def two(h, other, counted=1): h = copy.deepcopy(h); h["nostatus"] = "immigration_status" in other; h["people"].append(other); h["everybody"] = 2; h["counted"] = counted; h["married"] = "immigration_status" in other; return h
NOSTATUS = dict(age=34, weekly_hours_worked_before_lsr=0, immigration_status="UNDOCUMENTED"); STUDENT = dict(age=20, weekly_hours_worked_before_lsr=0, is_full_time_college_student=True)
YES, NO = [True] * 12, [False] * 12
S = {}
def add(name, y, hs, months=None): S[name] = (y, hs, months or [f"{y}-{m:02d}" for m in range(1, 13)])
pay = one(35, wage=1350, rent=500, bills=dict(water=330))
add("couple, one without status, water 330, rent 500", 2026, [two(pay, NOSTATUS)])
add("the same alone in the home", 2026, [pay])
add("the same with a student instead", 2026, [two(pay, STUDENT)])
add("couple, one without status, no bill", 2026, [two(pay | dict(bills={}), NOSTATUS)])
add("couple, one without status, water 35 and sewage 25, rent 700", 2026, [two(one(35, wage=1350, rent=700, bills=dict(water=35, sewage=25)), NOSTATUS)])
add("couple, one without status, water 60, rent 700", 2026, [two(one(35, wage=1350, rent=700, bills=dict(water=60)), NOSTATUS)])
add("couple, one without status, propane 300 that doesn't heat, rent 700", 2026, [two(one(35, wage=1350, rent=700, bills=dict(propane=300), fuel=["propane"], said="both"), NOSTATUS)])
poor = one(70, ss=1120, rent=219.50)
P = lambda x, **k: poor | dict(bills=dict(propane=x) if x else {}, fuel=["propane"] if x else [], said="both") | k
for x in (651.49, 651.50, 651.51): add(f"renter of 70, propane {x} that doesn't heat", 2026, [P(x)], ["2026-10"])
for x in (0, .01): add(f"renter of 70, rent 460, water 90, propane {x} a month, no heating entry", 2026, [poor | dict(rent=460, people=[poor["people"][0] | dict(rent=5520)], bills=dict(water=90, propane=x), fuel=["propane"] if x else [])], ["2026-10"])
W = one(35, wage=1500, rent=600.50)
for x, said in ((60, "both"), (60, "cooling")): add(f"worker, propane {x} that doesn't heat, entered: {said}", 2021, [W | dict(bills=dict(propane=x), fuel=["propane"], said=said)], ["2021-09", "2021-10"])
add("worker of 50, trash 28, assistance all year", 2026, [one(50, wage=1400, rent=640, bills=dict(trash=28), help=YES)], ["2026-06", "2026-07"])
add("must not move: renter of 70, propane 300 heats, both entered", 2026, [P(300, heats=True)])
add("must not move: the same in Ohio", 2026, [P(300, state="OH")])
add("must not move: renter of 70, coal 500, heating entered, cooling left out", 2026, [poor | dict(bills=dict(coal=500), fuel=["coal"], heats=True, said="heating")])
R = one(70, ss=1250, rent=650.50, bills=dict(water=42, sewage=23)); N1 = one(35, wage=1500, rent=600.50, bills=dict(water=35, sewage=25), entry="the year")
FEB, JAN = [False] + [True] * 11, [True] + [False] * 11
add("January false only, assistance from February, alone", 2026, [R | dict(help=FEB, entry="January only")])
add("January false only, assistance from February, beside a yearly entry", 2026, [R | dict(help=FEB, entry="January only"), N1])
add("January true only, assistance ends, beside a yearly entry", 2026, [R | dict(help=JAN, entry="January only"), N1])
add("false to June, assistance from July, beside a yearly entry", 2026, [R | dict(help=[False] * 6 + [True] * 6, entry="months to June"), N1])
add("the same with all twelve months, beside a yearly entry", 2026, [R | dict(help=FEB), N1])
kid = lambda n: dict(age=n)
def family(wage, rent, b, **k): h = one(35, wage=wage, rent=rent, bills=b, **k); h["people"] += [kid(6), kid(8)]; h["everybody"] = h["counted"] = 3; return h
add("parent of two, 2,500, rent 901.12, water 35 and sewage 25", 2026, [family(2500, 901.12, dict(water=35, sewage=25))])
add("adult, 1,500, rent 600.50, water 35 and sewage 25", 2026, [one(35, wage=1500, rent=600.50, bills=dict(water=35, sewage=25))])
add("adult, 1,500, rent 600.50, water 35", 2026, [one(35, wage=1500, rent=600.50, bills=dict(water=35))])
add("renter of 70, 1,250, rent 650.50, no bill, assistance all year", 2026, [R | dict(bills={}, help=YES)])
add("renter of 70, 1,250, rent 650.50, water 42 and sewage 23, no assistance", 2026, [R])
add("renter of 70, 1,250, rent 300.50, electricity 600 that doesn't heat", 2026, [one(70, ss=1250, rent=300.50, bills=dict(electricity=600), fuel=["electricity"], said="both")])
split = two(one(35, wage=1350, rent=250, bills=dict(water=330)), NOSTATUS | dict(rent=3000)); split["rent"] = 500
add("couple, one without status, each pays 250 of the rent, water 330", 2026, [split])
wood = one(70, ss=1250, rent=300.50, bills=dict(wood=800), fuel=["wood"], heats=True)
add("wood heat, no flag, no heating type, alone", 2026, [wood]); add("wood heat, heating type, alone", 2026, [wood | dict(heating_type=True)])
add("wood heat, heating type, beside a neighbor with both flags", 2026, [wood | dict(heating_type=True), one(70, ss=1250, rent=300.50, bills=dict(electricity=600), fuel=["electricity"], said="both")])
IDLE = dict(age=40, weekly_hours_worked_before_lsr=0)
limit = two(one(40, wage=1640, rent=1180, bills=dict(water=100.67, sewage=75)), IDLE); limit["married"] = True
add("couple of 40, one stopped by the time limit, worker pays 1,180 rent, water and sewage 175.67", 2026, [limit])
half = copy.deepcopy(limit); half["people"][0]["rent"] = half["people"][1]["rent"] = 7080
add("the same, each pays half of the rent", 2026, [half])
jobs = lambda e: {k: dict(situation=situation(hs, y, e), year=y, months=ms, variables=["snap", "snap_excess_shelter_expense_deduction", "snap_expense_counted_share", ENTRY]) for k, (y, hs, ms) in S.items()}
a, b, z = run("now", jobs(True), "single-now"), run("main", jobs(False), "single-main"), run("old", jobs(True), "single-old")
print("##### SINGLE: name | main | now | law | shelter deduction main, now | share | entry read")
for k, (y, hs, ms) in S.items():
    if "error" in a[k] or "error" in b[k]: print("ERROR", k, a[k].get("error"), b[k].get("error")); continue
    for i, h in enumerate(hs):
        o, n = [[row[i] for row in t[k]["snap"]] for t in (b, a)]; so, sn = [[round(row[i], 2) for row in t[k]["snap_excess_shelter_expense_deduction"]] for t in (b, a)]
        c = [law(h, y, int(m[-2:])) for m in ms] if y > 2023 else []
        print("  ", k, f"| home {i} |", round(sum(o), 2), "|", round(sum(n), 2), "|", sum(c), "| months", sorted(set(zip(o, n, c)) if c else set(zip(o, n))), "| shelter", sorted(set(zip(so, sn))) if len(ms) > 2 else list(zip(so, sn)), "| before this repair", round(sum(row[i] for row in z[k]["snap"]), 2) if "snap" in z[k] else z[k], "| share", a[k]["snap_expense_counted_share"][0][i], "| entry", [row[i] for row in a[k][ENTRY]], flush=True)

# A data file: rent with all bills in it, in California and Kentucky.
child = r'''
import json, os, sys
CORE, TREE = sys.argv[1:3]; sys.path[:0] = [CORE, TREE]
import pandas as pd
from policyengine_core.data import Dataset
from policyengine_us import Simulation
ZERO = {k: [0.0] for k in ("pre_subsidy_electricity_expense", "gas_expense", "bottled_gas_expense", "fuel_oil_expense", "wood_expense", "coal_expense", "other_heating_fuel_expense")}
STATES = dict(CA=6, KY=21, MA=25, NY=36, OR=41, WA=53)
kinds = [(f"{k}, utilities in the rent, no heating column", v, dict(tenant_pays_utilities=[False])) for k, v in STATES.items()]
kinds += [(f"{k}, telephone alone, other energy costs zero", v, dict(phone_expense=[600.0]) | ZERO) for k, v in STATES.items()]
kinds += [("KY, water and sewage", 21, dict(water_expense=[420.0], sewage_expense=[300.0])), ("KY, propane 651", 21, dict(bottled_gas_expense=[7812.0])), ("KY, wood 800", 21, dict(wood_expense=[9600.0]))]
for name, state, extra in kinds:
    c = {f"{e}_id": [0] for e in ("person", "household", "tax_unit", "spm_unit", "family", "marital_unit")}
    c |= {f"{k}__2026": v for k, v in (dict(age=[35], state_fips=[state], household_weight=[1], employment_income=[16200.0], weekly_hours_worked_before_lsr=[30.0], rent=[6606.0]) | extra).items()}
    s = Simulation(dataset=Dataset.from_dataframe(pd.DataFrame(c), time_period=2026))
    print("FILE", name, "|", float(s.calculate("snap", 2026)[0]), [float(s.calculate("snap", f"2026-{m:02d}")[0]) for m in (1, 4, 10)], flush=True)
'''
pathlib.Path("/w/child_file.py").write_text(child)
for t in ("main", "now", "old"):
    print("##### DATA FILE at", t, flush=True); subprocess.run([sys.executable, "-I", "-B", "/w/child_file.py", CORE, trees[t]])

T = trees["now"]; D = pathlib.Path(f"{T}/policyengine_us/variables/gov/usda/snap/income/deductions/shelter/snap_energy_assistance_helpers.py")
Q = f"{T}/policyengine_us/tests/policy/baseline/gov/usda/snap/income/deductions/snap_actual_utility_expense.yaml"; text = D.read_text()
STATUS = '    complete &= ~spm_unit.any(~person("is_snap_immigration_status_eligible", period))\n'
for name, a, b in (("without the test of status", STATUS, ""), ("with the array instead of each household's own entries", "    situation = situation or {}\n", "    return None\n    situation = situation or {}\n")):
    assert text.count(a) == 1, name; D.write_text(text.replace(a, b)); print("##### MUTANT", name)
    y = subprocess.run([sys.executable, "-I", "-B", "-c", start(T) + f"from policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [{Q!r}], {{'verbose': False}}))"], capture_output=True, text=True)
    print([l[:200] for l in y.stdout.splitlines() if re.search(r"^FAILED|\d+ (passed|failed)", l)][-8:])
    p = subprocess.run([sys.executable, "-I", "-B", "-c", start(T) + f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={T}', 'policyengine_us/tests/core/test_snap_neighbor_utility_entries.py']))"], capture_output=True, text=True)
    print([l[:200] for l in p.stdout.splitlines() if re.search(r"^FAILED|\d+ (passed|failed)", l)][-10:], flush=True)
D.write_text(text); print("##### END")

# The repository's tests on the commit itself, in a tree of its own.
os.environ["PROBEDIR"] = str(WORK / "tests"); os.environ["AT"] = "head"
code = f"import runpy, sys\nsys.path[:0] = [{CORE!r}]\nsys.argv = ['local_remote.py']\nrunpy.run_path({str(WORK / 'local_remote.py')!r}, run_name='__main__')"
print("##### TESTS", flush=True); sys.exit(subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode)
