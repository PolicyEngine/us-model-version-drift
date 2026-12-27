"""On a GitHub runner: Kentucky SNAP on main, with this change and by hand formulas, for invented households entered as a situation. Prints counts and at most 200 rows."""
import copy, json, math, os, pathlib, random, re, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
WORK = pathlib.Path(os.environ["SIMWORK"])
MAIN, BEFORE = (WORK / "base").read_text().split()[0], "38491cd79c687dcc10f4e6de4877649cbbf083bd"
trees = {}
for name, sha in (("now", MAIN), ("main", MAIN), ("before", BEFORE)):
    tree = trees[name] = f"/w/sim-{name}"
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
    if name == "now":
        subprocess.run(["git", "-C", tree, "apply", "--index", str(WORK / "change.patch")], check=True)
        have = subprocess.run(["git", "-C", tree, "write-tree"], capture_output=True, text=True).stdout.strip()
        assert have == (WORK / "tree.txt").read_text().split()[0], "another tree"
        print("now: commit", (WORK / "head").read_text().split()[0], "tree", have, flush=True)
    else:
        print(name, subprocess.run(["git", "-C", tree, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), flush=True)

def run(tree, job, tag):
    pathlib.Path(f"/w/{tag}.in.json").write_text(json.dumps(job))
    started = time.time()
    code = subprocess.run([sys.executable, "-I", "-B", str(WORK / "sim_child.py"), CORE, trees[tree], f"/w/{tag}.in.json", f"/w/{tag}.out.json"]).returncode
    print(f"{tag}: rc {code}, {time.time() - started:.0f} s", flush=True)
    return json.load(open(f"/w/{tag}.out.json"))

ENTRY = "has_snap_qualifying_energy_assistance"
FY = {  # fiscal year: largest allotments, standard deductions (1-3 and 4 people), shelter cap, heating, basic and telephone allowances, smallest benefit
    2024: ((291, 535, 766, 973), (198, 208), 672, 452, 395, 66, 23), 2025: ((292, 536, 768, 975), (204, 217), 712, 378, 322, 62, 23),
    2026: ((298, 546, 785, 994), (209, 223), 744, 388, 331, 64, 24), 2027: ((306, 562, 808, 1023), (217, 229), 769, 402, 343, 66, 25)}

def law(h, y, m):
    allot, std, cap, sua, lua, phone, least = FY[y + (m >= 10)]
    n = len(h["people"]); b = h["bills"]
    special = h["older"]
    income = 0.8 * h["wage"] + h["benefit"] - std[n == 4]
    counts = h["help"][m - 1] and (special or (y, m) < (2026, 7))
    kinds = sum([b.get("electricity", 0) > 0, b.get("water", 0) + b.get("sewage", 0) > 0, b.get("trash", 0) > 0, b.get("gas", 0) + b.get("cooking", 0) > 0, b.get("phone", 0) > 0])
    if h["heats"] or counts: utilities = sua
    elif kinds >= 2: utilities = lua
    elif set(k for k in b if b[k] > 0) == {"phone"}: utilities = phone
    else: utilities = sum(b.values())
    shelter = max(h["rent"] + utilities - income / 2, 0)
    if not special: shelter = min(shelter, cap)
    net = math.floor(round(max(income - shelter, 0), 4) + 0.5)
    snap = allot[n - 1] - math.ceil(round(net * 0.3, 2))
    return max(snap, least if n <= 2 else 0)


OTHER = dict(bottled="bottled_gas_expense", oil="fuel_oil_expense", wood="wood_expense", coal="coal_expense", other="other_heating_fuel_expense")
TYPES = dict(bottled="PROPANE", oil="FUEL_OIL", wood="WOOD", coal="COAL", other="OTHER")
NAMES = dict(water="water_expense", sewage="sewage_expense", trash="trash_expense", cooking="cooking_fuel_expense", phone="phone_expense", electricity="pre_subsidy_electricity_expense", gas="gas_expense") | OTHER
HEATING = ("electricity", "gas", *OTHER)

def draw(r, i):
    kind = r.choice(["worker", "older", "family", "grandparent", "worker and parent", "disabled"])
    wage = benefit = 0
    if kind == "worker": people = [dict(age=r.randint(25, 48), weekly_hours_worked_before_lsr=40)]; wage = 10 * r.randint(95, 160)
    if kind == "older": people = [dict(age=r.randint(66, 85), weekly_hours_worked_before_lsr=0)]; benefit = 10 * r.randint(105, 122)
    if kind == "disabled": people = [dict(age=r.randint(30, 59), weekly_hours_worked_before_lsr=0)]; benefit = 10 * r.randint(105, 122)
    if kind == "family": people = [dict(age=r.randint(27, 48), weekly_hours_worked_before_lsr=40)] + [dict(age=r.randint(3, 15)) for _ in range(r.randint(1, 3))]; wage = 10 * r.randint(160, 280)
    if kind == "grandparent": people = [dict(age=r.randint(66, 80), weekly_hours_worked_before_lsr=0), dict(age=r.randint(4, 15))]; benefit = 10 * r.randint(105, 122)
    if kind == "worker and parent": people = [dict(age=r.randint(27, 48), weekly_hours_worked_before_lsr=40), dict(age=r.randint(66, 80), weekly_hours_worked_before_lsr=0)]; wage = 10 * r.randint(60, 100); benefit = 10 * r.randint(105, 122)
    people[0]["rent"] = round(12 * r.choice([r.randint(50, 400) + .5, r.randint(300, 1100) + .25, r.randint(300, 1100)]), 2)
    if wage: people[0]["employment_income"] = 12 * wage
    if benefit:
        people[1 if kind == "worker and parent" else 0]["social_security_disability" if kind == "disabled" else "social_security_retirement"] = 12 * benefit
    way = r.choice(["none", "none", "all", "from", "until", "until"]); step = r.randint(1, 12)
    help_ = [dict(none=False, all=True).get(way, m >= step if way == "from" else m <= step) for m in range(1, 13)]
    h = dict(kind=kind, people=people, wage=wage, benefit=benefit, rent=people[0]["rent"] / 12, help=help_, older=kind not in ("worker", "family"), drop=r.randint(0, 11), type=None)
    if i % 3 == 0:  # a third heats with a fuel other than electricity and piped gas
        fuel = r.choice(list(OTHER))
        bills = {fuel: r.randint(400, 900) if r.random() < .5 else r.randint(20, 380)} | {k: r.randint(8, 140) for k in r.choice(["", "", "water", "water sewage", "trash", "phone", "electricity"]).split()}
        said = r.choice(["both", "both", "heating only", "cooling only", "cooling only", "neither", "type", "type", "type and cooling"])
        if "type" in said: h["type"] = TYPES[fuel]
        return h | dict(bills=bills, heats=True, cools="electricity" in bills and r.random() < .3, fuel=True, entry=r.choice(["full"] * 9 + ["nothing"]),
                        flags=dict(type="neither").get(said, "cooling only" if said == "type and cooling" else said), third=True)
    pattern = r.choice(["", "water", "sewage", "water sewage", "water sewage", "water sewage", "trash", "cooking", "phone", "water trash", "water sewage phone", "water phone", "electricity", "electricity", "gas", "electricity gas", "electricity water", "water sewage electricity", "high electricity", "high water", "high sewage"])
    high = "high" in pattern
    bills = {k: r.randint(200, 900) if high else r.randint(8, 140) for k in pattern.replace("high", "").split()}
    fuel = "electricity" in bills or "gas" in bills
    heats = fuel and r.random() < .3
    entry = r.choice(["full"] * 7 + ["nothing", "one month left out", "first half"])
    flags = r.choice(["both"] * 6 + ["heating only", "cooling only", "neither"]) if fuel else "neither"
    return h | dict(bills=bills, heats=heats, cools=heats and r.random() < .5, entry=entry, flags=flags, fuel=fuel, third=False)

def situation(homes, y, with_entry):
    s = dict(people={}, tax_units={}, marital_units={}, families={}, spm_units={}, households={})
    for i, h in enumerate(homes):
        ids = []
        for j, p in enumerate(h["people"]):
            key = f"p{i}x{j}"; ids.append(key); s["people"][key] = {k: {str(y): v} for k, v in p.items()}
        adults = [k for k, p in zip(ids, h["people"]) if p["age"] >= 18]; kids = [k for k in ids if k not in adults]
        for j, a in enumerate(adults):
            s["tax_units"][f"t{i}x{j}"] = {"members": [a] + (kids if j == 0 else [])}
        for k in ids: s["marital_units"][f"m{k}"] = {"members": [k]}
        s["families"][f"f{i}"] = {"members": ids}
        u = {"members": ids} | {NAMES[k]: {str(y): 12 * v} for k, v in h["bills"].items()}
        heating = h["heats"] and (h.get("third") or not h["cools"])
        if h["fuel"]:
            if h["flags"] in ("both", "heating only"): u["has_heating_expense"] = {str(y): heating}
            if h["flags"] in ("both", "cooling only"): u["has_cooling_expense"] = {str(y): h["cools"]}
        if h.get("type"): u["heating_type"] = {str(y): h["type"]}
        if with_entry and h["entry"] != "nothing":
            months = [m for m in range(1, 13) if not (h["entry"] == "one month left out" and m - 1 == h["drop"]) and not (h["entry"] == "first half" and m > 6)]
            u[ENTRY] = {f"{y}-{m:02d}": h["help"][m - 1] for m in months}
        s["spm_units"][f"s{i}"] = u
        s["households"][f"h{i}"] = {"members": ids, "state_code": {str(y): h.get("state", "KY")}}
    return s

def sort(h, y):
    b = set(k for k, v in h["bills"].items() if v > 0)
    n = sum([bool(b & {"electricity"}), bool(b & {"water", "sewage"}), "trash" in b, bool(b & {"gas", "cooking", *OTHER}), "phone" in b])
    bills = ("heats with another fuel" if h["third"] else "heats or cools with electricity or gas") if h["heats"] else "no bill" if not b else "telephone alone" if b == {"phone"} else "water and sewage alone" if b == {"water", "sewage"} else "two kinds" if n >= 2 else "one electricity or gas bill" if b & set(HEATING) else "one other bill"
    counts = [h["help"][m - 1] and (h["older"] or (y, m) < (2026, 7)) for m in range(1, 13)]
    return bills, "help counts all year" if all(counts) else "help counts part of the year" if any(counts) else "no help counts"

same = lambda p, q: all(abs(u - v) < .02 for u, v in zip(p, q))
far = lambda p, c: round(sum(p) - sum(c), 2)
r = random.Random(2712261)
YEARS, N = (2024, 2025, 2026), 400
homes = {y: [draw(r, i) for i in range(N)] for y in YEARS}
job = lambda entries, hs=homes: {str(y): dict(situation=situation(hs[y], y, entries), year=y) for y in YEARS}
now, old, before = run("now", job(True), "draw-now"), run("main", job(False), "draw-main"), run("before", job(True), "draw-before")
four, further, groups, moves, left, losers, caught = {}, {}, {}, {}, {}, [], 0
def add(d, k, n=1): d[k] = d.get(k, 0) + n
def verdict(a, b, c): return "right on main and now" if same(a, c) and same(b, c) else "right only now" if same(a, c) else "right only on main" if same(b, c) else "right in neither"
for y in YEARS:
    for i, h in enumerate(homes[y]):
        a, b, z = [[x[i] for x in t[str(y)]["snap"]] for t in (now, old, before)]
        c = [law(h, y, m) for m in range(1, 13)]
        full = h["entry"] == "full" and (not h["fuel"] or h["flags"] == "both")
        group = ("a third, another heating fuel" if h["third"] else "the others") + (", all entries" if full else ", an entry missing")
        add(groups, group); add(four, verdict(a, b, c)); add(four, group + ": " + verdict(a, b, c))
        if not full and not same(a, b): add(further, "an entry missing and yet not main's amount")
        worse = [m for m in range(12) if abs(a[m] - c[m]) > abs(b[m] - c[m]) + .02]; year = abs(far(a, c)) > abs(far(b, c)) + .05
        if worse: add(further, "further in a month")
        if year: add(further, "further over the year")
        if any(abs(z[m] - c[m]) > abs(b[m] - c[m]) + .02 for m in range(12)): caught += 1
        if worse or year or (full and not same(a, c)) or (not full and not same(a, b)):
            losers.append((y, i, h["kind"], h["wage"], h["benefit"], h["rent"], h["bills"], h["heats"], h["type"], h["entry"], h["flags"], "".join("NY"[x] for x in h["help"]), "now", a, "main", b, "law", c))
        key = " | ".join(sort(h, y))
        if not same(a, b):
            t = moves.setdefault(key, [0, 0, 0, 0.0, 0.0]); d = far(a, b); t[0] += 1; t[1] += d > 0; t[2] += d < 0; t[3] = max(t[3], d); t[4] = min(t[4], d)
        t = left.setdefault(key, [0, 0, 0, 0.0, 0.0]); d = far(b, c); t[0] += same(b, c); t[1] += not same(b, c) and d < 0; t[2] += not same(b, c) and d >= 0; t[3] = min(t[3], d); t[4] = max(t[4], d)
print("##### DRAW of", sum(map(len, homes.values())), json.dumps(groups)); print("FOUR", json.dumps(four, indent=0)); print("FURTHER than on main", json.dumps(further), "| further in a month at the commit before", caught)
print("losers", len(losers))
for row in losers[:100]: print(row)
print("WHO MOVES: kind | how many, up, down, largest up a year, largest down a year")
for k in sorted(moves): print("  ", k, moves[k])
print("ON MAIN, which stays without the entries: kind | right, too little, too much, largest too little a year, largest too much a year")
for k in sorted(left): print("  ", k, left[k])
# The third again, in a run where nobody enters either flag and each gives its heating type.
alone = {y: [h | dict(flags="neither", type=TYPES[next(k for k in h["bills"] if k in OTHER)]) for h in homes[y] if h["third"]] for y in YEARS}
a, b = run("now", job(True, alone), "type-now"), run("main", job(False, alone), "type-main")
t = {}
for y in YEARS:
    for i, h in enumerate(alone[y]):
        p, q = [[x[i] for x in k[str(y)]["snap"]] for k in (a, b)]; c = [law(h, y, m) for m in range(1, 13)]
        add(t, verdict(p, q, c)); add(t, "same as main" if same(p, q) else "not main's amount")
print("##### THE THIRD, heating type entered, no flag in the run", json.dumps(t), flush=True)

# Single households, each alone in its run unless the name says otherwise.
def person(age, ss=0, wage=0, rent=0, kids=0):
    p = dict(age=age, weekly_hours_worked_before_lsr=40 if wage else 0, rent=rent) | (dict(social_security_retirement=ss) if ss else {}) | (dict(employment_income=wage) if wage else {})
    return dict(kind="", people=[p] + [dict(age=9 - 2 * k) for k in range(kids)], wage=wage / 12, benefit=ss / 12, rent=rent / 12, bills={}, heats=False, cools=False, help=[False] * 12, entry="full", flags="both", fuel=False, drop=0, older=age >= 60, type=None, third=False)
def but(h, **k):
    h = copy.deepcopy(h) | k; h["fuel"] = bool(set(h["bills"]) & set(HEATING)); return h
YES, NO = [True] * 12, [False] * 12
first = lambda n: [m < n for m in range(12)]
jobs, truth = {}, {}
def one(name, h, y, months="year"):
    for what, g in ((name, h), (name + ", nothing entered", but(h, entry="nothing", flags="neither"))):
        jobs[what] = dict(situation=situation([g], y, True), year=y) | ({} if months == "year" else dict(months=months))
        truth[what] = [law(h, y, m) for m in (range(1, 13) if months == "year" else [int(x[-2:]) for x in months])]
OCT = ["2026-10"]
parent, adult, r68, r70 = person(35, wage=30_000, rent=10_813.44, kids=2), person(35, wage=18_000, rent=7_206), person(68, ss=15_000, rent=7_806), person(70, ss=15_000, rent=7_806)
for bills in (dict(water=35, sewage=25), dict(water=35, sewage=25, electricity=50), dict(water=35), dict(sewage=25), {}): one(f"parent of two, {bills}", but(parent, bills=bills), 2026, OCT)
for bills in (dict(water=35, sewage=25), dict(water=35, trash=20), dict(water=35, phone=50), dict(water=35), dict(cooking=30), dict(phone=50)): one(f"adult, {bills}", but(adult, bills=bills), 2026, OCT)
ws = dict(water=40, sewage=25)
one("68, help", but(r68, bills=ws, help=YES), 2026, OCT); one("68, no help", but(r68, bills=ws), 2026, OCT)
one("68, no bill, help", but(r68, help=YES), 2026, OCT)
one("68, heat apart, no help", but(r68, bills=ws | dict(gas=60), heats=True), 2026, OCT)
one("40 of 68's kind, no help", but(person(40, wage=15_600, rent=7_806), bills=ws), 2026, OCT)
r40 = person(40, wage=15_600, rent=7_200)
for y, m in ((2023, "2023-10"), (2025, "2025-06"), (2025, "2025-08"), (2026, "2026-07")):
    for help_ in (YES, NO): one(f"40 in {m}, {'help' if help_[0] else 'no help'}", but(r40, bills=dict(water=30, sewage=20), help=help_), y, [m])
family = but(person(35, wage=30_780, rent=8_580, kids=2), bills=dict(water=48, sewage=17))
one("family 2025, help all year", but(family, help=YES), 2025); one("family 2025, help until July", but(family, help=first(7)), 2025)
worker = but(person(40, wage=21_600, rent=7_806), bills=dict(water=138, sewage=138))
one("worker 2026, help until June", but(worker, help=first(6)), 2026); one("worker 2026, no help", worker, 2026)
for bills in ({}, dict(water=42, sewage=23)):
    for help_ in (YES, NO): one(f"70 in 2026, {bills}, {'help' if help_[0] else 'no help'}", but(r70, bills=bills, help=help_), 2026)
low = person(70, ss=15_000, rent=3_606)
one("70, electricity 600, help", but(low, bills=dict(electricity=600), help=YES), 2026); one("70, electricity 600, no help", but(low, bills=dict(electricity=600)), 2026); one("70, electricity 360, no help", but(low, bills=dict(electricity=360)), 2026)
poor = person(70, ss=13_440, rent=2_634)
for fuel in ("gas", *OTHER):
    one(f"70, {fuel} 651, heats", but(poor, bills={fuel: 651}, heats=True, third=True), 2026)
    g = but(poor, bills={fuel: 651}, heats=True, third=True, flags="cooling only"); name = f"70, {fuel} 651, heats, only cooling entered"
    jobs[name] = dict(situation=situation([g], 2026, True), year=2026); truth[name] = [law(g, 2026, m) for m in range(1, 13)]
    if fuel != "gas":
        g = but(g, flags="neither", type=TYPES[fuel]); n = but(poor, bills=dict(electricity=651)); name = f"70, {fuel} 651, heats, type entered, beside a neighbor with both flags"
        jobs[name] = dict(situation=situation([g, n], 2026, True), year=2026); truth[name] = [law(g, 2026, m) for m in range(1, 13)]
    one(f"70, {fuel} 651, doesn't heat", but(poor, bills={fuel: 651}), 2026)
one("45,000 and two children", but(person(35, wage=45_000, rent=16_800, kids=2), bills=dict(water=35, sewage=25)), 2026)
s = situation([but(low, bills=dict(electricity=600))], 2026, True); s["people"]["p0x0"]["social_security_retirement"] = {"2026": None}
s["axes"] = [[{"name": "social_security_retirement", "count": 3, "min": 13_800, "max": 15_000, "period": "2026"}]]
jobs["chart of three incomes, electricity 600"] = dict(situation=s, year=2026, months=OCT); truth["chart of three incomes, electricity 600"] = [111]
s = situation([but(r68, bills=ws), but(r68, bills=ws)], 2026, True); s["spm_units"]["s0"][ENTRY] = {"2026": False}
jobs["68, a yearly false beside a neighbor's months"] = dict(situation=s, year=2026, months=OCT); truth["68, a yearly false beside a neighbor's months"] = [55]
plain = copy.deepcopy(jobs)
for part in plain.values():
    for u in part["situation"]["spm_units"].values(): u.pop(ENTRY, None)
a, b = run("now", jobs, "single-now"), run("main", plain, "single-main")
print("##### SINGLE: name | main, now, by law (the year, or the month)")
for k in jobs:
    if "error" in a[k] or "error" in b[k]: print("ERROR", k, a[k].get("error"), b[k].get("error")); continue
    m, n = [[row if "chart" in k else row[0] for row in t[k]["snap"]] for t in (b, a)]
    print(k, "|", *(x if "chart" in k else round(sum(x), 2) for x in (m, n, truth[k])), "| by month", n[:1], n[-1:], flush=True)

print("##### MUTANTS: the test files with one condition taken out", flush=True)
T = trees["now"]
D = f"{T}/policyengine_us/variables/gov/usda/snap/income/deductions/shelter/"
P = f"{T}/policyengine_us/tests/policy/baseline/gov/usda/snap/income/deductions/"
others = "".join(f'                "{n}",\n' for n in OTHER.values())
mutants = {
    "nothing taken out": (D + "snap_energy_assistance_helpers.py", "return complete\n\n    # Any", "return complete\n\n    # Any"),
    "only electricity and piped gas need the flags": (D + "snap_energy_assistance_helpers.py", others, ""),
    "a neighbor's flags are enough": (D + "snap_energy_assistance_helpers.py", "        if units:", "        if False:"),
    "water and sewage count once without the year's entries": (D + "snap_utility_allowance_type.py", "lua.water_and_sewage_count_once) & complete", "lua.water_and_sewage_count_once)"),
}
for name, (path, x, w) in mutants.items():
    text = pathlib.Path(path).read_text()
    if text.count(x) != 1: print("no such line for", name); continue
    pathlib.Path(path).write_text(text.replace(x, w))
    start = f"import os, sys\nsys.path[:0] = [{CORE!r}, {T!r}]\nos.chdir({T!r})\n"
    y = subprocess.run([sys.executable, "-I", "-B", "-c", start + f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{P + 'has_snap_qualifying_energy_assistance.yaml'!r}, {P + 'snap_actual_utility_expense.yaml'!r}], {{'verbose': False}}))"""], capture_output=True, text=True)
    p = subprocess.run([sys.executable, "-I", "-B", "-c", start + f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={T}', 'policyengine_us/tests/core/test_snap_neighbor_utility_entries.py']))"], capture_output=True, text=True)
    print("MUTANT", name, "| YAML", [l for l in y.stdout.splitlines() if re.search(r"\d+ (passed|failed)", l)][-1:], "| Python", [l for l in p.stdout.splitlines() if re.search(r"\d+ (passed|failed)", l)][-1:], flush=True)
    pathlib.Path(path).write_text(text)
print("##### END")
