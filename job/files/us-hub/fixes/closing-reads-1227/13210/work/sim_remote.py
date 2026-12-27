"""On a GitHub runner: compare Kentucky SNAP at two commits of policyengine-us with a hand calculation, for households entered as a situation. Prints counts and at most 200 rows."""
import copy, json, math, os, pathlib, random, re, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
WORK = pathlib.Path(os.environ["SIMWORK"])
HEAD, BASE = "38491cd79c687dcc10f4e6de4877649cbbf083bd", "69d43299b041e9c1d181d1ade0e40290e075335c"
trees = {}
for name, sha in (("head", HEAD), ("base", BASE)):
    tree = trees[name] = f"/w/sim-{name}"
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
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

NAMES = dict(water="water_expense", sewage="sewage_expense", trash="trash_expense", cooking="cooking_fuel_expense", phone="phone_expense", electricity="pre_subsidy_electricity_expense", gas="gas_expense")
def draw(r, y):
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
    pattern = r.choice(["", "water", "sewage", "water sewage", "water sewage", "water sewage", "trash", "cooking", "phone", "water trash", "water sewage phone", "water phone", "electricity", "electricity", "gas", "electricity gas", "electricity water", "water sewage electricity", "high electricity", "high water", "high sewage"])
    high = "high" in pattern
    bills = {k: r.randint(200, 900) if high else r.randint(8, 140) for k in pattern.replace("high", "").split()}
    fuel = "electricity" in bills or "gas" in bills
    heats = fuel and r.random() < .3
    way = r.choice(["none", "none", "all", "from", "until", "until"]); step = r.randint(1, 12)
    help_ = [dict(none=False, all=True).get(way, m >= step if way == "from" else m <= step) for m in range(1, 13)]
    entry = r.choice(["full"] * 7 + ["nothing", "one month left out", "first half"])
    flags = r.choice(["both"] * 6 + ["heating only", "cooling only", "neither"]) if fuel else "neither"
    return dict(kind=kind, people=people, wage=wage, benefit=benefit, rent=people[0]["rent"] / 12, bills=bills, heats=heats, cools=heats and r.random() < .5,
                help=help_, entry=entry, flags=flags, older=kind not in ("worker", "family"), fuel=fuel, drop=r.randint(0, 11))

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
        heating = h["heats"] and not h["cools"]
        if h["fuel"]:
            if h["flags"] in ("both", "heating only"): u["has_heating_expense"] = {str(y): heating}
            if h["flags"] in ("both", "cooling only"): u["has_cooling_expense"] = {str(y): h["cools"]}
        if with_entry and h["entry"] != "nothing":
            months = [m for m in range(1, 13) if not (h["entry"] == "one month left out" and m - 1 == h["drop"]) and not (h["entry"] == "first half" and m > 6)]
            u[ENTRY] = {f"{y}-{m:02d}": h["help"][m - 1] for m in months}
        s["spm_units"][f"s{i}"] = u
        s["households"][f"h{i}"] = {"members": ids, "state_code": {str(y): h.get("state", "KY")}}
    return s

r = random.Random(271226)
YEARS, N = (2024, 2025, 2026), 400
homes = {y: [draw(r, y) for _ in range(N)] for y in YEARS}
now = run("head", {str(y): dict(situation=situation(homes[y], y, True), year=y) for y in YEARS}, "draw-head")
old = run("base", {str(y): dict(situation=situation(homes[y], y, False), year=y) for y in YEARS}, "draw-base")
tally, losers = {}, []
def add(k, n=1): tally[k] = tally.get(k, 0) + n
for y in YEARS:
    if "error" in now[str(y)] or "error" in old[str(y)]:
        print("ERROR", y, now[str(y)].get("error"), old[str(y)].get("error")); continue
    for i, h in enumerate(homes[y]):
        a, b = [x[i] for x in now[str(y)]["snap"]], [x[i] for x in old[str(y)]["snap"]]
        c = [law(h, y, m) for m in range(1, 13)]
        full = h["entry"] == "full" and (not h["fuel"] or h["flags"] == "both")
        same = lambda p, q: all(abs(u - v) < .02 for u, v in zip(p, q))
        group = "all entries" if full else "entries incomplete"
        add(f"{y} {group}")
        if full:
            add(f"{group}: " + ("right on main and now" if same(a, c) and same(b, c) else "right only now" if same(a, c) else "RIGHT ONLY ON MAIN" if same(b, c) else "right in neither"))
        else:
            add(f"{group}: " + ("same as main in every month" if same(a, b) else "MOVED"))
        worse = [m for m in range(12) if abs(a[m] - c[m]) > abs(b[m] - c[m]) + .02]
        year = abs(sum(a) - sum(c)) > abs(sum(b) - sum(c)) + .05
        if worse: add("FURTHER IN A MONTH")
        if year: add("FURTHER OVER THE YEAR")
        if worse or year or (full and not same(a, c)) or (not full and not same(a, b)):
            losers.append((y, i, h["kind"], h["wage"], h["benefit"], h["rent"], h["bills"], "heats" if h["heats"] else "", h["entry"], h["flags"], "".join("ty"[x] if False else "TF"[not x] for x in h["help"]), "now", a, "main", b, "law", c))
print("##### DRAW", json.dumps(tally, indent=0)); print("losers", len(losers))
for row in losers[:60]: print(row)

# Single households: on a chart (axes), two neighbors, late entries, other fuels, a reform.
y = 2026
older = lambda **k: dict(kind="older", people=[dict(age=70, weekly_hours_worked_before_lsr=0, rent=k.pop("rent", 3_606), social_security_retirement=k.pop("ss", 15_000))], bills={}, heats=False, cools=False, help=[False] * 12, entry="full", flags="both", fuel=False, drop=0) | k
electric = older(bills=dict(electricity=600), fuel=True)
water = older(bills=dict(water=35, sewage=30), rent=7_806)
def axes(s, count, low, high):
    s = copy.deepcopy(s); s["people"]["p0x0"]["social_security_retirement"] = {str(y): None}
    s["axes"] = [[{"name": "social_security_retirement", "count": count, "min": low, "max": high, "period": str(y)}]]; return s
V = ["snap", "snap_utility_allowance_type", "snap_actual_utility_expense", ENTRY]
M = ["2026-01", "2026-10"]
one = lambda s, **k: dict(situation=s, year=y, months=M, variables=V) | k
jobs = {
    "electricity, a point": one(situation([electric], y, True)),
    "electricity, a chart of 3 incomes (15,000 is the third)": one(axes(situation([electric], y, True), 3, 13_800, 15_000)),
    "water and sewage, a point": one(situation([water], y, True)),
    "water and sewage, a chart of 3 incomes (15,000 is the third)": one(axes(situation([water], y, True), 3, 13_800, 15_000)),
    "two neighbors, both with electricity and the year's entries, only the first with the two flags": one(situation([electric, electric | dict(flags="neither")], y, True)),
    "two neighbors, only the second with entries": one(situation([water | dict(entry="nothing"), water], y, True)),
}
s = situation([water, water], y, True); s["spm_units"]["s0"][ENTRY] = {"2026": False}
jobs["two neighbors, the first with one entry for the year, the second by month"] = one(s)
s = situation([water, water], y, True); s["spm_units"]["s0"][ENTRY] = {"2026": False}; s["spm_units"]["s1"][ENTRY] = {"2026": True}
jobs["two neighbors, one entry for the year each, false and true"] = one(s)
def fuel(name, monthly, rent, **extra):
    s = situation([older(rent=rent)], y, True); s["spm_units"]["s0"] |= {name: {"2026": 12 * monthly}} | {k: {"2026": v} for k, v in extra.items()}; return s
for name in ("bottled_gas_expense", "fuel_oil_expense", "wood_expense", "coal_expense", "other_heating_fuel_expense"):
    jobs[f"{name} of 600 a month, nothing on heating"] = one(fuel(name, 600, 1_206))
    jobs[f"{name} of 600 a month, heating said"] = one(fuel(name, 600, 1_206, has_heating_expense=True))
jobs["gas of 600 a month, nothing on heating"] = one(fuel("gas_expense", 600, 1_206))
LIMIT = "gov.usda.snap.income.deductions.utility.heat_and_eat_requires_elderly_disabled"
young = dict(kind="worker", people=[dict(age=40, weekly_hours_worked_before_lsr=40, rent=7_206, employment_income=15_600)], bills=dict(water=30, sewage=20), heats=False, cools=False, help=[True] * 12, entry="full", flags="both", fuel=False, drop=0)
jobs["a worker of 40 with help all year"] = one(situation([young], y, True), months=["2026-06", "2026-07"])
jobs["the same with the limit of 2025 repealed"] = one(situation([young], y, True), months=["2026-06", "2026-07"], reform={LIMIT: {"2025-07-01.2035-12-31": False}})
jobs["the electricity household under the same reform"] = one(situation([electric], y, True), reform={LIMIT: {"2025-07-01.2035-12-31": False}})
# The same on main's side: strip the new entry. All twelve months, so that the year can be added up.
def other_fuel(name, yearly, rent, kind=None, neighbor=False, benefit=13_440, cooling_said=False, water=0):
    homes_ = [older(rent=rent, ss=benefit)] + ([older(rent=rent, ss=benefit)] if neighbor else [])
    s = situation(homes_, y, True); u = s["spm_units"]["s0"]; u[name] = {"2026": yearly}
    if kind: u["heating_type"] = {"2026": kind}
    if cooling_said: u["has_cooling_expense"] = {"2026": False}
    if neighbor: s["spm_units"]["s1"] |= {"pre_subsidy_electricity_expense": {"2026": 720}, "has_heating_expense": {"2026": False}, "has_cooling_expense": {"2026": False}}
    return dict(situation=s, year=y, variables=V)
for name, kind in (("gas_expense", "NATURAL_GAS"), ("bottled_gas_expense", "PROPANE"), ("fuel_oil_expense", "FUEL_OIL"), ("wood_expense", "WOOD"), ("coal_expense", "COAL"), ("other_heating_fuel_expense", "OTHER")):
    for yearly, rent in ((7_812, 2_634), (4_800, 780), (1_200, 6_594)):
        jobs[f"YEAR {name} {yearly} rent {rent}, heating not said, cooling said"] = other_fuel(name, yearly, rent, cooling_said=True)
        jobs[f"YEAR {name} {yearly} rent {rent}, heating type {kind}, alone"] = other_fuel(name, yearly, rent, kind)
        jobs[f"YEAR {name} {yearly} rent {rent}, heating type {kind}, with a neighbor who enters both flags"] = other_fuel(name, yearly, rent, kind, neighbor=True)
print("##### SINGLE")
plain = copy.deepcopy(jobs)
for part in plain.values():
    for u in part["situation"]["spm_units"].values(): u.pop(ENTRY, None)
after, before = run("head", jobs, "single-head"), run("base", plain, "single-base")
for k in jobs:
    a, b = after[k], before[k]
    if "error" in a or "error" in b: print("ERROR", k, a.get("error"), b.get("error")); continue
    if k.startswith("YEAR"): print(k, "| now", round(sum(x[0] for x in a["snap"]), 2), a["snap_utility_allowance_type"][0][0], "| main", round(sum(x[0] for x in b["snap"]), 2), b["snap_utility_allowance_type"][0][0])
    else: print(k, "| now", json.dumps(a), "| main", json.dumps(b["snap"]), json.dumps(b["snap_utility_allowance_type"]))

print("##### MUTANTS", flush=True)
S = f"{T}/policyengine_us/variables/gov/usda/snap/income/deductions/shelter/"
P = f"{T}/policyengine_us/tests/policy/baseline/gov/usda/snap/income/deductions/"
mutants = {
    "water and sewage count once without the year's entries": (S + "snap_utility_allowance_type.py", "lua.water_and_sewage_count_once) & complete", "lua.water_and_sewage_count_once)"),
    "electricity and gas need no flags": (S + "snap_energy_assistance_helpers.py", "if not (fuel & complete).any():", "if True:"),
    "a neighbor's flags are enough": (S + "snap_energy_assistance_helpers.py", "        if units:", "        if False:"),
}
for name, (path, a, b) in mutants.items():
    text = pathlib.Path(path).read_text()
    if text.count(a) != 1: print("no such line for", name); continue
    pathlib.Path(path).write_text(text.replace(a, b))
    code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {T!r}]
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{P + 'has_snap_qualifying_energy_assistance.yaml'!r}, {P + 'snap_actual_utility_expense.yaml'!r}], {{'verbose': False}}))"""
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    print("MUTANT", name, "| rc", done.returncode, "|", [l for l in done.stdout.splitlines() if re.search(r"\d+ (passed|failed)", l)][-1:], flush=True)
    pathlib.Path(path).write_text(text)
print("##### PYTHON TESTS", flush=True)
T = trees["head"]
files = [f"{T}/policyengine_us/tests/{f}" for f in ("core/test_ssi_deeming_calculation_counts.py", "test_income_concept_parity.py", "test_state_benefit_railroad_income.py", "core/test_snap_heat_and_eat.py", "code_health/test_source_conflicts.py")]
files = [f for f in files if pathlib.Path(f).exists()]
print(len(files), "files", flush=True)
subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {T!r}]\nos.chdir({T!r})\nimport pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={T}', *{files!r}]))"])

print("##### END")
