"""On a GitHub runner: draws Colorado families, runs them on two commits one after the other, compares. Prints counts and at most 60 rows."""
import json, os, pathlib, random, subprocess, sys, time

YEARS = [2015, 2019, 2022, 2023, 2024, 2025, 2026, 2027, 2030]
FPG = {2015: (11770, 4160), 2019: (12490, 4420), 2022: (13590, 4720), 2023: (14580, 5140), 2024: (15060, 5380), 2025: (15650, 5500), 2026: (15960, 5680), 2027: (16360, 5820), 2030: (17600, 6270)}
S = ["ambulance", "er_visit", "imaging", "inpatient", "lab", "outpatient", "physician_services", "prescription", "urgent_care"]
LOW0 = dict(er_visit=3, urgent_care=1)
LOW1 = dict(ambulance=2, er_visit=3, inpatient=2, outpatient=2, physician_services=2, prescription=(1, 1), urgent_care=1)
MID = dict(ambulance=15, er_visit=30, imaging=5, inpatient=20, lab=5, outpatient=5, physician_services=5, prescription=(3, 10), urgent_care=20)
TOP = dict(ambulance=25, er_visit=50, imaging=10, inpatient=50, lab=10, outpatient=10, physician_services=10, prescription=(5, 15), urgent_care=30)
RL = dict(er_visit=3, urgent_care=1)
PLANS = ["UNKNOWN", "COLORADO_ACCESS", "DENVER_HEALTH", "KAISER_PERMANENTE", "ROCKY_MOUNTAIN_NO_COPAY", "ROCKY_MOUNTAIN_LOW_COPAY", "ROCKY_MOUNTAIN_HIGH_COPAY"]
E = "co_chp_copays_charged"

def one(table, s, brand):
    v = table.get(s, 0)
    return v[brand] if isinstance(v, tuple) else v

def copay(year, late, ratio, plan, s, brand):
    # 10 CCR 2505-3 section 320.1 with the state plan's band starts from July 1, 2023; plan tables from the members' handbooks
    new = year > 2023 or (year == 2023 and late)
    a, b = (1.56, 2.13) if new else (1.57, 2.01)
    state = one(LOW0 if ratio < 1.01 else LOW1 if ratio < a else MID if ratio < b else TOP, s, brand)
    if plan == "DENVER_HEALTH": return 0
    if plan == "KAISER_PERMANENTE" and (year > 2024 or (year == 2024 and late)): return 0
    if year >= 2024 and plan.startswith("ROCKY"):
        return min(state, 0 if plan.endswith("NO_COPAY") else one(RL if "LOW" in plan else MID, s, brand))
    return state

def draw(year, n, seed):
    r = random.Random(f"{seed}-{year}"); out = []
    for i in range(n):
        na, nk = r.choice([1, 1, 2]), r.choice([1, 1, 2, 3])
        base = FPG[year][0] + FPG[year][1] * (na + nk - 1)
        t = r.choice([1.2, 1.47, 1.5, 1.56, 1.56, 1.8, 2.01, 2.13, 2.13, 2.3, 2.5, 2.6, 2.61, 2.63, 2.65, 2.65, 2.8])
        cents = round(base * t * 100) + r.choice([-1, 0, 1, 2, r.randint(-90000, 90000)])
        w = [cents] if na == 1 else [cents // 3, cents - cents // 3]
        preg = r.random() < .08
        people = [dict(age=r.randint(24, 60), employment_income=x / 100) for x in w]
        if preg: people[0].update(age=r.randint(20, 40), is_pregnant=True)
        ages = [r.choice([0, 1, 5, 6, 8, 12, 17, 18, 18, 19, 20]) for _ in range(nk)]
        meta = []
        for j, p in enumerate(people + [dict(age=x) for x in ages]):
            if j >= na: people.append(p)
            who = j >= na or (j == 0 and preg)
            total = charge = 0
            if who:
                plan = r.choice(PLANS); p["co_chp_copay_schedule"] = plan
                exempt = bool(p.get("is_pregnant")) or r.random() < .03
                if r.random() < .06: p["immigration_status"] = "UNDOCUMENTED"
                if r.random() < .04: p["is_ssi_recipient_for_medicaid"] = True
                for s in r.sample(S, r.choice([1, 1, 2, 3, 9])):
                    events = r.choice([1, 1, 2, 3]); amount = 0
                    for _ in range(events):
                        price = r.choice([800, 2000, 4500, 10000, r.randint(500, 90000)])
                        brand, late = r.randint(0, 1), r.random() < .5
                        free = exempt or (s == "physician_services" and r.random() < .2) or (s == "er_visit" and r.random() < .2)
                        c = 0 if free else min(price, 100 * copay(year, late, cents / 100 / base, plan, s, brand))
                        amount += price; charge += c
                    p[s + "_expense"] = amount / 100; total += amount
                if r.random() < .5: p[E] = charge / 100
            meta.append(dict(who=who, total=total / 100, charge=charge / 100, entered=E in p, ratio=round(cents / 100 / base, 6)))
        out.append(dict(people=people, na=na, meta=meta))
    return out

def worker(tree, core, out, has_entry):
    sys.path[:0] = [core, tree]
    import policyengine_us
    from policyengine_us import Simulation
    print("runs", policyengine_us.__file__, flush=True)
    res = {}
    for y in YEARS:
        sit = {k: {} for k in ("people", "tax_units", "marital_units", "families", "spm_units", "households")}; names = []
        for i, f in enumerate(draw(y, N, SEED)):
            ids = [f"p{i}_{j}" for j in range(len(f["people"]))]; names += ids
            for n, p in zip(ids, f["people"]):
                sit["people"][n] = {k: {y: v} for k, v in p.items() if has_entry or k != E}
            for g in ("tax_units", "families", "spm_units"): sit[g][f"{g}{i}"] = {"members": ids}
            sit["households"][f"h{i}"] = {"members": ids, "state_code": {y: "CO"}}
            sit["marital_units"][f"m{i}"] = {"members": ids[:f["na"]]}
            for n in ids[f["na"]:]: sit["marital_units"]["m" + n] = {"members": [n]}
        sim = Simulation(situation=sit)
        res[y] = {v: [float(x) for x in sim.calculate(v, y)] for v in ("co_chp", "co_chp_eligible", "is_medicaid_eligible")}
        if y == 2026: res[y]["household_net_income"] = [float(x) for x in sim.calculate("household_net_income", y)]
        print(y, len(names), "people", flush=True)
    json.dump(res, open(out, "w"))

N, SEED = int(os.environ.get("DRAWN", "300")), "read-13300"
if len(sys.argv) > 1 and sys.argv[1] == "worker":
    worker(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5] == "1"); sys.exit()
CORE = next(p for p in sys.path if "/runtime/core-" in p)
res = {}
for name, sha in (("main", os.environ["MAINC"]), ("now", os.environ["CHANGE"])):
    tree = f"/w/tree-{name}"; subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(20)
    subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
    print(name, subprocess.run(["git", "-C", tree, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), flush=True)
    subprocess.run([sys.executable, "-I", "-B", __file__, "worker", tree, CORE, f"/w/{name}.json", "1" if name == "now" else "0"], check=True)
    res[name] = json.load(open(f"/w/{name}.json"))
count, rows, moved_without, moved_nonmember, wrong_member, worse, finite = {}, [], 0, 0, 0, 0, True
span = [0, 0]
for y in YEARS:
    m, h = res["main"][str(y)], res["now"][str(y)]; k = 0
    assert m["co_chp_eligible"] == h["co_chp_eligible"]
    for i, f in enumerate(draw(y, N, SEED)):
        for j, q in enumerate(f["meta"]):
            a, b, el = m["co_chp"][k], h["co_chp"][k], h["co_chp_eligible"][k] > 0; med = h["is_medicaid_eligible"][k] > 0; k += 1
            finite &= a == a and b == b and abs(a) < 1e9 and abs(b) < 1e9
            if not q["who"]: moved_without += a != b; continue
            g = ("member" if el else "Medicaid" if med else "other non-member") + (", entered" if q["entered"] else ", left out")
            law = q["total"] - q["charge"] if el else None
            c = count.setdefault(g, dict(n=0, moved=0, right_both=0, only_now=0, only_main=0, neither=0, further=0)); c["n"] += 1; c["moved"] += a != b
            if not q["entered"]: moved_without += a != b
            if q["entered"] and not el: moved_nonmember += a != b
            if a != b: span = [min(span[0], b - a), max(span[1], b - a)]
            if el:
                ra, rb = abs(a - law) < .015, abs(b - law) < .015
                c["right_both" if ra and rb else "only_now" if rb else "only_main" if ra else "neither"] += 1
                far = abs(b - law) > abs(a - law) + .015; c["further"] += far
                if far or (q["entered"] and not rb): rows.append((y, i, j, q, a, b, law))
print("families", N * len(YEARS)); [print(g, c) for g, c in sorted(count.items())]
print("moved without an entry", moved_without, "| non-members who moved", moved_nonmember, "| finite", finite, "| moves from", round(span[0], 2), "to", round(span[1], 2))
print("household_net_income 2026 the same:", res["main"]["2026"]["household_net_income"] == res["now"]["2026"]["household_net_income"])
print("losers", len(rows)); [print(x) for x in rows[:60]]
