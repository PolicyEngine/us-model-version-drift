"""On a GitHub runner: made-up Missouri families with child care, on two commits of policyengine-us, against amounts worked out from the state's workbooks and charts. Then a table of single
households on three commits, and main's formula check. Prints counts, totals and at most 200 rows."""
import json, pathlib, random, subprocess, sys, time

MAIN, BEFORE = "a3f3034a03ce35c30c05124ace5453e912c75d6a", "19bacaf10b8da653dce2fe872e054d7980c50e78"
HERE = pathlib.Path(sys.argv[0]).resolve().parent
SRC = HERE.parent / "src"
WORK = pathlib.Path("/w/count"); WORK.mkdir(parents=True, exist_ok=True)
CORE = next(p for p in sys.path if "/runtime/core-" in p)
say = lambda *a: print(*a, flush=True)
say("core", CORE.split("/")[-1])
subprocess.run([sys.executable, "-I", str(HERE / "law_tables.py"), str(SRC), str(WORK / "law.json")], check=True)
LAW = json.load(open(WORK / "law.json"))

def tree(sha, name, patch=None):
    t = f"/w/count-tree-{name}"; git = lambda *a, **k: subprocess.run(["git", "-C", t, "-c", "user.name=t", "-c", "user.email=t@example.com", *a], capture_output=True, text=True, **k)
    subprocess.run(["git", "init", "-q", t], check=True)
    for _ in range(3):
        if not git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha).returncode: break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD", check=True)
    if patch:
        git("apply", "--index", str(patch), check=True); git("commit", "-q", "-m", "change", check=True)
        assert git("rev-parse", "HEAD^{tree}").stdout.strip() == (HERE / "count-tree.txt").read_text().strip(), "another tree"
        say("the change's tree is the commit's tree")
    say(name, git("rev-parse", "HEAD").stdout.strip()); return t

# ---- the state's tables. Monthly top of Traditional care and of Transitional Levels 1 to 3, by family size; the charts of October 2023 and November 2025.
C23 = {2: (2465, 3040, 3532, 3976), 3: (3108, 3833, 4455, 5014), 4: (3750, 4625, 5375, 6050), 5: (4392, 5417, 6295, 7086), 6: (5036, 6210, 7218, 8124)}
C25 = {2: (2644, 3261, 3789, 4265), 3: (3331, 4109, 4775, 5374), 4: (4019, 4956, 5760, 6484), 5: (4706, 5804, 6746, 7593), 6: (5394, 6652, 7731, 8702)}
SMI85 = {2: 5261.22, 3: 6499.10, 4: 7737.05, 5: 8975.01, 6: 10212.89}
FEE = [(5, 3.25, 2.25), (7.5, 3.75, 2.5), (8.75, 4.4, 2.9), (10, 5, 3.3)]   # Traditional, 25% of the state median or more; Levels 1 to 3
LADDER = {}  # below 25% of the state median: $1 a year
SHARE = (1, .8, .6, .5)

def daily(county, kind, age, hours, special, protective, keeps, y, m):
    """A child's lawful daily rate: the workbooks, and the notice that a provider keeps a higher earlier rate."""
    i = (0 if age < 2 else 1 if age < 5 else 2) * 3 + (0 if hours >= 5 else 1 if hours >= 3 else 2); w = "ps" if protective else "base"
    old = LAW["old"][LAW["c24"][county]][kind][w][i]
    if (y, m) < (2025, 10): rate = old
    else:
        rate = LAW["new"][LAW["c25"][county]][kind][w][i]
        if keeps: rate = max(rate, old)
    return rate * (1.25 if special and not protective else 1)

def parts(f, y, m):
    """Fee, funding share and income test by the state's charts."""
    top = (C23 if (y, m) <= (2025, 10) else C25)[f["size"]]; inc = f["month"]
    level = next((i for i, t in enumerate(top) if inc <= t), None)
    ok = level is not None and (f["enrolled"] or level == 0) and not (level == 3 and (y, m) >= (2026, 7))
    kids = f["kids"]; waived = any(k["special"] or k["protective"] for k in kids)
    if waived: fee = 0
    elif inc < .25 * SMI85[f["size"]] / .85: fee = 1 / 12
    else: fee = sum(FEE[level if level is not None else 3][0 if k["hours"] >= 5 else 1 if k["hours"] >= 3 else 2] * k["days"] for k in kids)
    return fee, SHARE[level] if level is not None else 0, ok

def pay(f, y, m, fee, share, ok):
    care = [(k, min(daily(f["county"], k["type"], k["age"], k["hours"], k["special"], k["protective"], k["keeps"], y, m) * k["days"], f["charge"])) for k in f["kids"]]
    return sum(a for k, a in care if k["protective"]) + (share * max(sum(a for k, a in care if not k["protective"]) - fee, 0) if ok else 0)

# ---- the families
rng = random.Random(1334827); COUNTIES = sorted(LAW["c24"]); TYPES = sorted(LAW["new"][next(iter(LAW["new"]))])
def family(y):
    while True:
        adults = rng.choice([1, 1, 2]); n = rng.choice([1, 1, 2, 2, 3]); size = adults + n
        if size > 6: continue
        inc = rng.randrange(400, int(C25[size][3] * 1.08)); smi = SMI85[size] / .85
        if .21 * smi < inc < .30 * smi: continue   # the median of the year decides there, which the chart doesn't show
        first = inc if adults == 1 or rng.random() < .4 else rng.randrange(1, inc)
        kids = []
        for _ in range(n):
            protective = rng.random() < .12
            kids.append(dict(age=rng.choice([0, 1, 2, 3, 4, 5, 7, 9, 12]), hours=rng.choice([2, 4, 6, 8]), days=rng.choice([8, 12, 20, 20, 23]), type=rng.choice(TYPES), protective=protective,
                             foster=protective and rng.random() < .6, special=rng.random() < .15, keeps=rng.random() < .5))
        return dict(year=y, size=size, month=inc, wages=[12 * first] + ([12 * (inc - first)] if adults == 2 else []), kids=kids, county=rng.choice(COUNTIES), enrolled=rng.random() < .85,
                    charge=3000 if rng.random() < .6 else rng.randrange(150, 2500))
YEARS = (2025, 2026, 2027); FAMILIES = {str(y): [family(y) for _ in range(1000)] for y in YEARS}
# A second draw: at least one child whose own rate fell by more than five cents in October 2025.
FELL = [(c, t, w, i) for c in COUNTIES for t in TYPES for w in ("base", "ps") for i in range(9) if LAW["old"][LAW["c24"][c]][t][w][i] > LAW["new"][LAW["c25"][c]][t][w][i] + .05]
def hit(y):
    f = family(y); w = rng.choice(["base", "ps"]); c, t, w, i = rng.choice([x for x in FELL if x[2] == w]); k = f["kids"][0]; f["county"] = c
    k.update(type=t, age=rng.choice([(0, 1), (2, 3, 4), (5, 7, 9, 12)][i // 3]), hours=(8, 4, 2)[i % 3], protective=w == "ps", foster=w == "ps" and rng.random() < .6, keeps=rng.random() < .8); return f
FAMILIES.update({f"{y} fell": [hit(y) for _ in range(1000)] for y in YEARS})
json.dump(FAMILIES, open(WORK / "families.json", "w"))

H = {}   # single households: people, unit entries, county, year
def home(name, year, wage, kids, county, unit=None, bill=60000, month=None): H[name] = dict(year=year, wage=wage, kids=kids, county=county, unit=unit or {}, bill=bill, month=month)
INF = dict(age=1, childcare_hours_per_day=8, childcare_attending_days_per_month=20, mo_ccs_provider_type="LICENSED_CENTER"); K = dict(mo_ccs_continuing_provider=True)
home("Howard infant, licensed center, entry", 2026, 24000, [{**INF, **K}], "HOWARD"); home("the same, no entry", 2026, 24000, [INF], "HOWARD")
home("the same, entry, 2025", 2025, 24000, [{**INF, **K}], "HOWARD"); home("the same, entry, 2027", 2027, 24000, [{**INF, **K}], "HOWARD")
home("Howard two infants, one with the entry", 2026, 24000, [{**INF, **K}, INF], "HOWARD")
home("Howard infant with a disability, entry", 2026, 24000, [{**INF, **K, "is_disabled": True}], "HOWARD")
home("Howard infant, entry, center charges 1,300 a month", 2026, 24000, [{**INF, **K}], "HOWARD", bill=15600)
FOS = dict(age=8, childcare_hours_per_day=8, childcare_attending_days_per_month=20, mo_ccs_provider_type="GROUP_HOME", is_in_foster_care=True)
home("St. Louis County foster child of 8, group home, entry", 2026, 24000, [{**FOS, **K}], "ST_LOUIS"); home("the same foster child, no entry", 2026, 24000, [FOS], "ST_LOUIS")
home("St. Louis County foster infant, group home, entry", 2026, 24000, [{**FOS, **K, "age": 1}], "ST_LOUIS")
home("Warren child of 8, registered center, entry", 2026, 24000, [{**INF, **K, "age": 8, "mo_ccs_provider_type": "REGISTERED_CENTER"}], "WARREN")
home("Cass child of 8, registered center, entry", 2026, 24000, [{**INF, **K, "age": 8, "mo_ccs_provider_type": "REGISTERED_CENTER"}], "CASS")
home("Jackson infant, entry, new rate higher", 2026, 24000, [{**INF, **K}], "JACKSON")
home("Howard infant without status, entry", 2026, 24000, [{**INF, **K, "immigration_status": "UNDOCUMENTED"}], "HOWARD")
home("Howard infant, entry, two persons at 2,800 a month in 2026", 2026, 33600, [{**INF, **K}], "HOWARD")
home("OPEN two persons at 2,644 a month", 2025, 31728, [INF], "JACKSON", month="2025-11"); home("OPEN two persons at 2,643 a month", 2025, 31716, [INF], "JACKSON", month="2025-11")
home("OPEN two persons at 2,500 a month", 2025, 30000, [INF], "JACKSON", month="2025-10"); home("OPEN two persons at 2,690 a month", 2026, 32280, [INF], "JACKSON", month="2026-02")
home("OPEN two persons at 2,800 a month, kept tier 7", 2026, 33600, [INF], "JACKSON", unit=dict(mo_ccs_assigned_fee_tier={"2026-01": 7}), month="2026-02")
home("SHOWS Howard infant, entry, two persons at 2,690 a month", 2026, 32280, [{**INF, **K}], "HOWARD"); home("SHOWS the same with a disability", 2026, 32280, [{**INF, **K, "is_disabled": True}], "HOWARD")
home("SHOWS Howard infant, entry, two persons at 4,000 a month", 2027, 48000, [{**INF, **K}], "HOWARD"); home("OPEN two persons at 2,643.83 a month, kept tier 7", 2025, 31726, [INF], "JACKSON", unit=dict(mo_ccs_assigned_fee_tier={"2025-01": 7}), month="2025-10")
home("September 2025, Howard infant, entry", 2025, 24000, [{**INF, **K}], "HOWARD", month="2025-09"); home("Warren child of 8 with a disability, half days, entry", 2026, 24000, [{**INF, **K, "age": 8, "childcare_hours_per_day": 4, "is_disabled": True, "mo_ccs_provider_type": "REGISTERED_CENTER"}], "WARREN")
json.dump(H, open(WORK / "singles.json", "w"))

SIDE = '''
import json, sys, traceback
sys.path[:0] = [CORE, TREE]
import policyengine_us
from policyengine_us import Simulation, CountryTaxBenefitSystem
print("package", policyengine_us.__file__, flush=True)
known = policyengine_us.system.system.variables if hasattr(policyengine_us, "system") else CountryTaxBenefitSystem().variables
print(NAME, "has the entry:", "mo_ccs_continuing_provider" in known, flush=True)
def run(families, entry):
    s = dict(people={}, tax_units={}, spm_units={}, households={})
    for h, f in enumerate(families):
        y = str(f["year"]); names = []
        for i, w in enumerate(f["wages"]):
            n = f"h{h}a{i}"; names.append(n); s["people"][n] = dict(age={y: 32}, employment_income={y: w}, immigration_status={y: "CITIZEN"}, weekly_hours_worked={y: 35})
        for i, k in enumerate(f["kids"]):
            n = f"h{h}k{i}"; names.append(n)
            s["people"][n] = dict(age={y: k["age"]}, is_tax_unit_dependent={y: True}, immigration_status={y: "CITIZEN"}, childcare_hours_per_day={y: k["hours"]}, childcare_attending_days_per_month={y: k["days"]},
                mo_ccs_provider_type={y: k["type"]}, is_disabled={y: k["special"]}, is_in_foster_care={y: k["foster"]}, receives_or_needs_protective_services={y: k["protective"] and not k["foster"]},
                **({"mo_ccs_continuing_provider": {y: k["keeps"]}} if entry else {}))
        s["tax_units"][f"t{h}"] = dict(members=names)
        s["spm_units"][f"s{h}"] = dict(members=names, mo_ccs_enrolled={y: f["enrolled"]}, spm_unit_pre_subsidy_childcare_expenses={y: f["charge"] * 12 * len(f["kids"])})
        s["households"][f"h{h}"] = dict(members=names, state_code={y: "MO"}, county={y: f["county"]})
    sim = Simulation(situation=s); out = dict(year=[float(x) for x in sim.calculate("mo_child_care_subsidies", y)])
    for v in ("mo_ccs", "mo_ccs_copay", "mo_ccs_adjusted_income", "mo_ccs_income_eligible", "mo_ccs_maximum_daily_benefit"):
        out[v] = [[float(x) for x in sim.calculate(v, f"{y}-{m:02d}")] for m in range(1, 13)]
    out["spm_unit_fpg"] = [[float(x) / 12 for x in sim.calculate("spm_unit_fpg", y)]] * 12
    return out
if COUNT:
    fam = json.load(open(WORK + "/families.json")); out = {}
    for y, rows in fam.items():
        for entry in ((False, True) if "mo_ccs_continuing_provider" in known else (False,)):
            out[y + ("+" if entry else "")] = run(rows, entry); print("ran", NAME, y, entry, flush=True)
    json.dump(out, open(WORK + "/" + NAME + ".json", "w"))
got = {}
for name, d in json.load(open(WORK + "/singles.json")).items():
    y = str(d["year"]); keep = lambda e: {k: v if isinstance(v, dict) else {y: v} for k, v in e.items() if k in known}
    s = dict(people=dict(a=dict(age={y: 32}, employment_income={y: d["wage"]}, immigration_status={y: "CITIZEN"}, weekly_hours_worked={y: 35})))
    for i, k in enumerate(d["kids"]): s["people"][f"k{i}"] = dict(is_tax_unit_dependent={y: True}, **keep({"immigration_status": "CITIZEN", **k}))
    m = list(s["people"]); s["tax_units"] = dict(t=dict(members=m)); s["spm_units"] = dict(s=dict(members=m, spm_unit_pre_subsidy_childcare_expenses={y: d["bill"]}, **keep({"mo_ccs_enrolled": True, **d["unit"]})))
    s["households"] = dict(h=dict(members=m, state_code={y: "MO"}, county={y: d["county"] + "_COUNTY_MO"}))
    try:
        sim = Simulation(situation=s); mm = d["month"] or f"{y}-11"
        got[name] = [round(float(sim.calculate("mo_child_care_subsidies", y)[0]), 2), mm, round(float(sim.calculate("mo_ccs", mm)[0]), 2), [round(float(x), 4) for x in sim.calculate("mo_ccs_maximum_daily_benefit", mm)[1:]], round(float(sim.calculate("mo_ccs_copay", mm)[0]), 2)]
    except Exception as e: got[name] = repr(e)[:200]
json.dump(got, open(WORK + "/" + NAME + "-singles.json", "w"))
'''
trees = {"head": tree(MAIN, "head", HERE / "count.patch"), "main": tree(MAIN, "main"), "before": tree(BEFORE, "before")}
for name, t in trees.items():
    code = f"CORE, TREE, WORK, NAME, COUNT = {CORE!r}, {t!r}, {str(WORK)!r}, {name!r}, {name != 'before'}\n" + SIDE
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code]); say("side", name, "rc", done.returncode)

say("\n##### Single households: a year's payment, one month's payment, daily rates, monthly fee")
homes = {n: json.load(open(WORK / f"{n}-singles.json")) if (WORK / f"{n}-singles.json").exists() else {} for n in ("before", "main", "head")}
for name in H: say("*", name, H[name]["year"]); [say("     ", n, homes[n].get(name)) for n in homes]

say("\n##### Count")
R = {n: json.load(open(WORK / f"{n}.json")) for n in ("head", "main")}; TOL = .6; printed = 0; rate_total = {}
BAND = ((1.5001, 1), (1.8501, .8), (2.1501, .6), (99, .5))
for entry in (False, True):
    for g in FAMILIES:
        y = int(g[:4]); now, old = R["head"][g + ("+" if entry else "")], R["main"][g]; c = dict.fromkeys("families moved higher lower right_on_both right_only_now right_only_on_main right_on_neither further further_with_main_limits right_now_with_main_limits right_main_with_main_limits".split(), 0)
        gain = (0, None); far = (0, None); start = 0; kid = dict.fromkeys("child_months right_on_both right_only_now right_only_on_main neither further".split(), 0); rows = []
        for h, f in enumerate(FAMILIES[g]):
            n = len(f["wages"]) + len(f["kids"]); law = law2 = 0; why = set()
            for m in range(1, 13):
                fee, share, ok = parts(f, y, m); law += pay(f, y, m, fee, share, ok)
                mfee, minc, mok, fpg = (now[v][m - 1][h] for v in ("mo_ccs_copay", "mo_ccs_adjusted_income", "mo_ccs_income_eligible", "spm_unit_fpg"))
                mshare = next(s for t, s in BAND if minc / fpg < t); assert abs(minc - f["month"]) < .02, (f, minc)
                law2 += pay(f, y, m, fee, mshare, bool(mok))
                if abs(mfee - fee) > .01: why.add(f"fee {mfee:.2f} not {fee:.2f}")
                if ok != bool(mok): why.add("income limit")
                elif ok and mshare != share: why.add("funding share")
                for i, k in enumerate(f["kids"]):
                    p = start + len(f["wages"]) + i; r = daily(f["county"], k["type"], k["age"], k["hours"], k["special"], k["protective"], k["keeps"], y, m)
                    a, b = abs(old["mo_ccs_maximum_daily_benefit"][m - 1][p] - r), abs(now["mo_ccs_maximum_daily_benefit"][m - 1][p] - r); kid["child_months"] += 1
                    kid["right_on_both" if a < .001 and b < .001 else "right_only_now" if b < .001 else "right_only_on_main" if a < .001 else "neither"] += 1; kid["further"] += b > a + .001
            a, b = old["year"][h], now["year"][h]; c["families"] += 1; c["moved"] += abs(a - b) > .01; c["higher"] += b > a + .01; c["lower"] += b < a - .01
            ra, rb = abs(a - law) < TOL, abs(b - law) < TOL; c["right_on_both" if ra and rb else "right_only_now" if rb else "right_only_on_main" if ra else "right_on_neither"] += 1
            c["right_now_with_main_limits"] += abs(b - law2) < TOL; c["right_main_with_main_limits"] += abs(a - law2) < TOL
            c["further_with_main_limits"] += abs(b - law2) > abs(a - law2) + TOL
            if b - a > gain[0]: gain = (b - a, dict(main=round(a, 2), now=round(b, 2), law=round(law, 2), f=f))
            if abs(b - law) > abs(a - law) + TOL:
                c["further"] += 1; d = abs(b - law) - abs(a - law); rows.append((round(d, 2), "main", round(a, 2), "now", round(b, 2), "law", round(law, 2), sorted(why), f["size"], f["month"], f["county"], "enrolled" if f["enrolled"] else "new"))
                if d > far[0]: far = (d, rows[-1])
            start += n
        say("\n==", "with the entry" if entry else "without the entry", g, c); say("   child's daily rate:", kid); say("   largest gain", gain)
        if rows: say("   largest step away from the law", far[1]); say("   causes", {str(k): sum(r[7] == list(k) for r in rows) for k in {tuple(r[7]) for r in rows}})
        for r in sorted(rows, reverse=True)[: min(12, 180 - printed)]: say("   further", *r); printed += 1

say("\n##### Formula check against main")
CLI = f"import sys\nsys.path[:0] = [{CORE!r}, {{t!r}}]\nimport importlib.metadata as m\ngo = [e for d in m.distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core'][0].load()\nsys.argv = ['policyengine-core', *{{a!r}}]\nsys.exit(go())"
for args in (["check-formulas", "--base-ref", MAIN], ["rules", "guard", "--base-ref", MAIN]):
    done = subprocess.run([sys.executable, "-B", "-c", CLI.format(t=trees["head"], a=args)], cwd=trees["head"], capture_output=True, text=True)
    say("##", " ".join(args), "rc", done.returncode); say((done.stdout + done.stderr)[-3500:])
