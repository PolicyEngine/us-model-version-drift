"""On a GitHub runner: Kentucky SNAP on main, with this change and by hand formulas. An independent reader's own households. Prints counts and at most 200 rows."""
import copy, json, math, os, pathlib, random, re, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
WORK = pathlib.Path(os.environ["SIMWORK"])
MAIN = (WORK / "base").read_text().split()[0]
trees = {}
for name in ("now", "main"):
    tree = trees[name] = f"/w/sim-{name}"
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", MAIN]).returncode: break
        time.sleep(20)
    subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
    if name == "now":
        subprocess.run(["git", "-C", tree, "apply", "--index", str(WORK / "change.patch")], check=True)
        have = subprocess.run(["git", "-C", tree, "write-tree"], capture_output=True, text=True).stdout.strip()
        assert have == (WORK / "tree.txt").read_text().split()[0], "another tree"
        print("now: commit", (WORK / "head").read_text().split()[0], "tree", have, flush=True)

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
    if h["heats"] or (h["help"][m - 1] and (h["special"] or y * 12 + m < 2026 * 12 + 7)): costs = h["rent"] * part + sua
    else:
        kinds = ("electricity" in b) + bool({"water", "sewage"} & set(b)) + ("trash" in b) + bool({"gas", "propane", "oil", "wood", "coal", "other", "cooking"} & set(b)) + ("phone" in b)
        if kinds > 1: costs = h["rent"] * part + lua
        elif set(b) == {"phone"}: costs = h["rent"] * part + phone
        else: costs = (h["rent"] + sum(b.values())) * part
    over = max(0, round(costs, 2) - income / 2)
    if not h["special"]: over = min(over, cap)
    net = math.floor(max(0, income - over) + .5 + 1e-7)
    return max(top[n - 1] - math.ceil(net * 3 / 10 - 1e-9), least if n < 3 else 0)

def home(kind, r):
    p, w, s, kids = [], 0, 0, 0
    if kind == "worker": w = r.randrange(950, 1601, 5); p = [dict(age=r.randint(25, 57), weekly_hours_worked_before_lsr=40, employment_income=12 * w)]
    if kind == "older renter": s = r.randrange(1040, 1231, 5); p = [dict(age=r.randint(62, 88), weekly_hours_worked_before_lsr=0, social_security_retirement=12 * s)]
    if kind == "disabled person": s = r.randrange(1040, 1231, 5); p = [dict(age=r.randint(25, 58), weekly_hours_worked_before_lsr=0, social_security_disability=12 * s)]
    if kind == "parent and children": kids = r.randint(1, 3); w = r.randrange(1500, 2701, 5); p = [dict(age=r.randint(26, 50), weekly_hours_worked_before_lsr=40, employment_income=12 * w)] + [dict(age=r.randint(2, 15)) for _ in range(kids)]
    if kind == "couple": w = r.randrange(400, 901, 5); s = r.randrange(1040, 1231, 5); p = [dict(age=r.randint(26, 57), weekly_hours_worked_before_lsr=40, employment_income=12 * w), dict(age=r.randint(66, 80), weekly_hours_worked_before_lsr=0, social_security_retirement=12 * s)]
    if kind == "partner without status": w = r.randrange(950, 1601, 5); p = [dict(age=r.randint(26, 57), weekly_hours_worked_before_lsr=40, employment_income=12 * w), dict(age=r.randint(25, 55), weekly_hours_worked_before_lsr=0, immigration_status="UNDOCUMENTED")]
    if kind == "partner without status and children":
        kids = r.randint(1, 2); w = r.randrange(1500, 2301, 5); p = [dict(age=r.randint(26, 50), weekly_hours_worked_before_lsr=40, employment_income=12 * w), dict(age=r.randint(25, 50), weekly_hours_worked_before_lsr=0, immigration_status="UNDOCUMENTED")] + [dict(age=r.randint(2, 15)) for _ in range(kids)]
    if kind == "parent and student": w = r.randrange(950, 1601, 5); p = [dict(age=r.randint(41, 57), weekly_hours_worked_before_lsr=40, employment_income=12 * w), dict(age=r.randint(19, 21), weekly_hours_worked_before_lsr=0, is_full_time_college_student=True)]
    out = kind in ("partner without status", "partner without status and children", "parent and student")
    return dict(kind=kind, people=p, wage=w, benefit=s, everybody=len(p), counted=len(p) - out, special=kind in ("older renter", "disabled person", "couple"))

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
        if entry and h["entry"] == "site": u[ENTRY] = {str(y): -1}
        elif entry and h["entry"] != "nothing":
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
    why = {}
    for y in homes:
        for i, h in enumerate(homes[y]):
            if "without status" not in h["kind"] or h["entry"] not in ("twelve months", "the year") or (h["fuel"] and h["said"] != "both"): continue
            n, o = [[row[i] for row in t[str(y)]["snap"]] for t in (a, b)]
            on = [h["heats"] or (h["help"][m - 1] and y * 12 + m < 2026 * 12 + 7) for m in range(1, 13)]; names_ = {k for k, v in h["bills"].items() if v > 0}
            count_ = ("electricity" in names_) + bool({"water", "sewage"} & names_) + ("trash" in names_) + bool({"gas", "propane", "oil", "wood", "coal", "other", "cooking"} & names_) + ("phone" in names_)
            alone = count_ == 1 and names_ != {"phone"}
            cause = "heat, no change" if h["heats"] else "water and sewage, some month without the allowance" if names_ == {"water", "sewage"} and not all(on) else "one other bill, some month without the allowance" if alone and not all(on) else "assistance only" if any(on) else "nothing new"
            t = why.setdefault(cause, dict(homes=0, same=0, nearer=0, further=0, most_further=0, right_on_main_only=0)); t["homes"] += 1
            c = [law(h, y, m) for m in range(1, 13)]; d = sum(abs(p - q) for p, q in zip(n, c)) - sum(abs(p - q) for p, q in zip(o, c))
            t["same" if abs(d) < .05 else "further" if d > 0 else "nearer"] += 1; t["most_further"] = max(t["most_further"], round(d, 2)); t["right_on_main_only"] += eq(o, c) and not eq(n, c)
    print("#####", title); print("homes with a partner without status, all entries, by what the change does (sum of the months' distances):"); [print("  ", k, json.dumps(v)) for k, v in why.items()]; print(json.dumps(four)); [print("  ", k, json.dumps(group[k])) for k in sorted(group)]
    rows.sort(key=lambda t: -t[0]); print("rows further from the law, or not right with all entries:", len(rows))
    for t in rows[:show]: print("  ", t)
    sys.stdout.flush()

# Single households, each alone in its run unless the name says otherwise.
def one(age, wage=0, ss=0, rent=0, **k):
    p = dict(age=age, weekly_hours_worked_before_lsr=40 if wage else 0, rent=round(12 * rent, 2)) | ({"employment_income": 12 * wage} if wage else {}) | ({"social_security_retirement": 12 * ss} if ss else {})
    return dict(kind="", people=[p], wage=wage, benefit=ss, rent=rent, everybody=1, counted=1, special=age >= 60, bills={}, fuel=[], heats=False, help=[False] * 12, said="neither", entry="twelve months", gap=0) | k
def two(h, other, counted=1): h = copy.deepcopy(h); h["people"].append(other); h["everybody"] = 2; h["counted"] = counted; h["married"] = "immigration_status" in other; return h
NOSTATUS = dict(age=34, weekly_hours_worked_before_lsr=0, immigration_status="UNDOCUMENTED"); STUDENT = dict(age=20, weekly_hours_worked_before_lsr=0, is_full_time_college_student=True)
YES, NO = [True] * 12, [False] * 12
S = {}
def add(name, y, hs, months=None): S[name] = (y, hs, months or [f"{y}-{m:02d}" for m in range(1, 13)])

# A partner whom the work rule's three months stop: out of the unit, share 0.75 in the model. The worker pays every bill (MS 5520(B): nothing is taken off then).
IDLE = dict(age=34, weekly_hours_worked_before_lsr=0)
def idle(h): h = two(h, IDLE); h["married"] = True; return h
pay = one(35, wage=1350, rent=500, bills=dict(water=330))
add("couple, one stopped by the work rule, water 330, rent 500 (law: worker pays all)", 2026, [idle(pay)])
add("couple, one without status, water 330, rent 500", 2026, [two(pay, NOSTATUS)])
add("couple, one without status, water 27.50 each side of nothing, rent 843.49", 2026, [two(one(35, wage=1350, rent=843.49, bills=dict(water=27.5)), NOSTATUS)])
parent = dict(age=70, weekly_hours_worked_before_lsr=0, immigration_status="UNDOCUMENTED")
def old(h): h = two(h, parent); h["married"] = False; return h
add("worker of 40 with a parent of 70 without status, water 60, rent 900.50, assistance all year", 2026, [old(one(40, wage=1500, rent=900.50, bills=dict(water=60), help=YES))])
add("the same without assistance", 2026, [old(one(40, wage=1500, rent=900.50, bills=dict(water=60)))])
site = one(70, ss=1250, rent=650.50, bills=dict(water=42, sewage=23), entry="site")
add("renter of 70, water and sewage 65, the website's default of -1 for the year", 2026, [site])
add("renter of 70, electricity 600, website's defaults: -1 and no cooling", 2026, [one(70, ss=1250, rent=300.50, bills=dict(electricity=600), fuel=["electricity"], said="cooling", entry="site")])
add("renter of 70, water and sewage 65, all false", 2026, [one(70, ss=1250, rent=650.50, bills=dict(water=42, sewage=23))])
jobs = lambda e: {k: dict(situation=situation(hs, y, e), year=y, months=ms, variables=["snap", "snap_excess_shelter_expense_deduction", "snap_expense_counted_share", ENTRY]) for k, (y, hs, ms) in S.items()}
a, b = run("now", jobs(True), "single-now"), run("main", jobs(False), "single-main")
print("##### SINGLE: name | main | now | law | shelter deduction main, now | share | entry read")
for k, (y, hs, ms) in S.items():
    if "error" in a[k] or "error" in b[k]: print("ERROR", k, a[k].get("error"), b[k].get("error")); continue
    for i, h in enumerate(hs):
        o, n = [[row[i] for row in t[k]["snap"]] for t in (b, a)]; so, sn = [[round(row[i], 2) for row in t[k]["snap_excess_shelter_expense_deduction"]] for t in (b, a)]
        c = [law(h, y, int(m[-2:])) for m in ms] if y > 2023 else []
        print("  ", k, f"| home {i} |", round(sum(o), 2), "|", round(sum(n), 2), "|", sum(c), "| months", sorted(set(zip(o, n, c)) if c else set(zip(o, n))), "| shelter", sorted(set(zip(so, sn))) if len(ms) > 2 else list(zip(so, sn)), "| share", a[k]["snap_expense_counted_share"][0][i], "| entry", [row[i] for row in a[k][ENTRY]], flush=True)

# A data file: rent with all bills in it, in California and Kentucky.
child = r'''
import json, os, sys
CORE, TREE = sys.argv[1:3]; sys.path[:0] = [CORE, TREE]
import pandas as pd
from policyengine_core.data import Dataset
from policyengine_us import Simulation
for name, state, extra in (("California, bills in the rent", 6, dict(tenant_pays_utilities=[False])), ("California, telephone only, heat in the rent, no electricity", 6, dict(tenant_pays_utilities=[True], heat_expense_included_in_rent=[True], phone_expense=[1080.0], pre_subsidy_electricity_expense=[0.0])), ("California, telephone only, zero for every fuel", 6, dict(tenant_pays_utilities=[True], phone_expense=[1080.0], **{k: [0.0] for k in ("pre_subsidy_electricity_expense", "gas_expense", "bottled_gas_expense", "fuel_oil_expense", "wood_expense", "coal_expense", "other_heating_fuel_expense")})), ("Kentucky, bills in the rent", 21, dict(tenant_pays_utilities=[False])), ("Kentucky, water and sewage", 21, dict(water_expense=[420.0], sewage_expense=[300.0])), ("Kentucky, propane 651", 21, dict(bottled_gas_expense=[7812.0]))):
    c = {f"{e}_id": [0] for e in ("person", "household", "tax_unit", "spm_unit", "family", "marital_unit")}
    c |= {f"{k}__2026": v for k, v in (dict(age=[35], state_fips=[state], household_weight=[1], employment_income=[16200.0], weekly_hours_worked_before_lsr=[30.0], rent=[6606.0]) | extra).items()}
    s = Simulation(dataset=Dataset.from_dataframe(pd.DataFrame(c), time_period=2026))
    print("FILE", name, "|", float(s.calculate("snap", 2026)[0]), [float(s.calculate("snap", f"2026-{m:02d}")[0]) for m in (1, 4, 10)], flush=True)
'''
pathlib.Path("/w/child_file.py").write_text(child)
for t in ("main", "now"):
    print("##### DATA FILE at", t, flush=True); subprocess.run([sys.executable, "-I", "-B", "/w/child_file.py", CORE, trees[t]])
print("##### END")
