"""On a GitHub runner: draw invented wage histories, run them at two commits of policyengine-us that are on GitHub, and print counts and at most 200 losers."""
import json, math, os, pathlib, random, shutil, subprocess, sys, time
from fractions import Fraction

CORE = next(p for p in sys.path if "/runtime/core-" in p)
HEADC, MAINC = os.environ["HEADC"], os.environ["MAINC"]
trees = {}
for name, sha in (("head", HEADC), ("main", MAINC)):
    t = trees[name] = f"/w/tree-{name}"
    subprocess.run(["git", "init", "-q", t], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", t, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", t, "checkout", "-q", "FETCH_HEAD"], check=True)
    print(name, subprocess.run(["git", "-C", t, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), flush=True)

work = pathlib.Path("/w/draw"); work.mkdir(exist_ok=True)
rng = random.Random(13341)
MINW = {2025: 15, 2026: 16, 2027: 17}
LOW = {2025: 77, 2026: 82, 2027: 87}
HIGH = {2025: 723, 2026: 745, 2027: 777}


def history():
    top = min(max(rng.lognormvariate(9.0, 0.7), 500), 60000)
    q = [round(top * (1 if rng.random() < .3 else rng.random()), 2) for _ in range(4)]
    for i in range(1, 4):
        if rng.random() < .2:
            q[i] = 0.0
    c = sorted((round(x * 100) for x in q), reverse=True)
    c[0] = max(c[0], 100)
    return c


def claimant():
    return dict(q=history(), weeks=rng.choice([1, 2, 6, 12, 20, 26, 26, 26, 40]), earn=0 if rng.random() < .75 else rng.randrange(0, 40000))


def units(n):
    made = []
    for i in range(n):
        both = rng.random() < .5
        made.append(dict(claimants=[claimant()] + ([claimant()] if both else []), kids=rng.choice([0, 0, 1, 2, 3, 5]), omit=[rng.random() < .5, rng.random() < .5]))
    return made


def pay(c, s, year):
    """R.I. Gen. Laws 28-44-6, -9, -11 and -14 in whole cents, without the allowance. Returns rate, full weeks, base total, weekly base."""
    h, b = c["q"][0], sum(c["q"])
    m = MINW[year] * 100
    fits = b <= 4 * h if s is None else (0 <= s <= h and h + s <= b <= h + 3 * s and (s or b == h))
    if s is None:
        s = min(max(-(-(b - h) // 3), 0), h)
    rate = min(max(math.floor(Fraction(385, 10000) * (h + s) / 200), LOW[year]), HIGH[year])
    ok = fits and ((h >= 200 * m and 2 * b >= 3 * h and b >= 400 * m) or b >= 1200 * m)
    e = Fraction(c["earn"], 100)
    base = max(rate - max(e - rate // 2, 0), 0) if e < Fraction(3, 2) * rate else 0
    total = min(math.floor(Fraction(33, 100) * b / 100), 26 * rate)
    weeks = max(c["weeks"] - 1, 0) if e < rate and ok else 0
    weeks = min(weeks, math.ceil(total / base)) if base > 0 else 0
    return rate, weeks, base, total


def unit_pay(u, entered, year):
    """Household amount; the first claimant takes the allowance first, as the model does."""
    out, first = 0, None
    for i, (c, s) in enumerate(zip(u["claimants"], entered)):
        rate, weeks, base, total = pay(c, s, year)
        claims = weeks > 0
        kids = min(u["kids"], 5)
        full = min(kids * max(15, Fraction(rate, 20)), max(50, Fraction(rate, 4))) if claims else 0
        allow = math.floor(full * base / rate)
        carry = weeks if i == 0 else max(weeks - first, 0)
        if i == 0:
            first = weeks
        out += min(base * weeks, total) + allow * carry
    return float(out)


CHILD = r'''
import json, sys
import numpy as np
from policyengine_us import CountryTaxBenefitSystem, Simulation
job = json.load(open(sys.argv[1]))
res = {}
for key, spec in job.items():
    year = spec["year"]
    sit = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    order = []
    for n, u in enumerate(spec["units"]):
        mem = []
        for i, p in enumerate(u["people"]):
            pid = f"p{n}_{i}"
            sit["people"][pid] = {k: {str(year): v} for k, v in p.items()}
            mem.append(pid)
        adults = [m for m, p in zip(mem, u["people"]) if not p.get("is_tax_unit_dependent")]
        sit["marital_units"][f"m{n}"] = {"members": adults}
        for m in mem:
            if m not in adults:
                sit["marital_units"]["m" + m] = {"members": [m]}
        for g in ("families", "tax_units", "spm_units"):
            sit[g][f"{g}{n}"] = {"members": mem}
        sit["households"][f"h{n}"] = {"members": mem, "state_code": {str(year): "RI"}}
        order += [n] * len(mem)
    sim = Simulation(situation=sit)
    ui = np.asarray(sim.calculate("ri_ui", year), dtype=float)
    res[key] = np.bincount(order, weights=ui, minlength=len(spec["units"])).round(2).tolist()
    print(key, len(order), "people", flush=True)
json.dump(res, open(sys.argv[2], "w"))
'''
(work / "child.py").write_text(CHILD)


def people(u, entered, year):
    out = []
    for i, (c, s) in enumerate(zip(u["claimants"], entered)):
        p = dict(age=45 - i, is_tax_unit_head=i == 0, is_tax_unit_spouse=i == 1, ri_ui_high_quarter_wages=c["q"][0] / 100, ri_ui_base_period_wages=sum(c["q"]) / 100, weeks_unemployed=c["weeks"], ri_ui_gross_weekly_earnings=c["earn"] / 100)
        if s is not None:
            p["ri_ui_second_high_quarter_wages"] = s / 100
        out.append(p)
    return out + [dict(age=5 + k, is_tax_unit_dependent=True) for k in range(u["kids"])]


job, want, drawn = {}, {}, {}
FULL = dict(weeks=26, earn=0)
NAMED = [
    dict(claimants=[dict(q=[426600, 213400, 0, 0], **FULL), dict(q=[4000000] * 4, **FULL)], kids=5, omit=[True, False]),
    dict(claimants=[dict(q=[800000, 400000, 0, 0], **FULL)], kids=3, omit=[True]),
    dict(claimants=[dict(q=[1500000, 500000, 0, 0], **FULL)], kids=0, omit=[True]),
    dict(claimants=[dict(q=[4000000] * 4, **FULL), dict(q=[426600, 213400, 0, 0], **FULL)], kids=5, omit=[False, True]),
]
for year in (2025, 2026, 2027):
    us = drawn[year] = NAMED + units(700)
    for mode in ("entered", "omitted", "mixed", "zero"):
        ent = []
        for u in us:
            true = [c["q"][1] for c in u["claimants"]]
            ent.append({"entered": true, "omitted": [None] * len(true), "zero": [0] * len(true), "mixed": [None if o else t for t, o in zip(true, u["omit"])]}[mode])
        key = f"{year} {mode}"
        job[key] = dict(year=year, units=[dict(people=people(u, e, year)) for u, e in zip(us, ent)])
        want[key] = [unit_pay(u, e, year) for u, e in zip(us, ent)]
(work / "job.json").write_text(json.dumps(job))
got = {}
for name, t in trees.items():
    code = f"import sys\nsys.path[:0] = [{CORE!r}, {t!r}]\nsys.argv = ['x', '/w/draw/job.json', '/w/draw/{name}.json']\nexec(compile(open('/w/draw/child.py').read(), 'child', 'exec'))"
    subprocess.run([sys.executable, "-I", "-B", "-c", code], check=True)
    got[name] = json.loads((work / f"{name}.json").read_text())

losers = []
for key in job:
    year, mode = key.split()
    now, old, hand = got["head"][key], got["main"][key], want[key]
    law = want[f"{year} entered"]
    n = len(now)
    print(f"{key}: units {n}; now differs from the hand calculation {sum(abs(a - b) > .02 for a, b in zip(now, hand))}; moved from main {sum(abs(a - b) > .02 for a, b in zip(now, old))}; "
          f"closer to the law {sum(abs(a - l) < abs(b - l) - .02 for a, b, l in zip(now, old, law))}; further {sum(abs(a - l) > abs(b - l) + .02 for a, b, l in zip(now, old, law))}; "
          f"above the law {sum(a > l + .02 for a, l in zip(now, law))}, most {max(a - l for a, l in zip(now, law)):.2f}; below {sum(a < l - .02 for a, l in zip(now, law))}, most {max(l - a for a, l in zip(now, law)):.2f}; law pays {sum(l > 0 for l in law)}; now zero though law pays {sum(a == 0 and l > 0 for a, l in zip(now, law))}")
    for i, (a, b, l) in enumerate(zip(now, old, law)):
        if mode in ("omitted", "mixed", "entered") and (abs(a - l) > abs(b - l) + .02 or abs(a - hand[i]) > .02):
            losers.append((key, i, b, a, l, hand[i], drawn[int(year)][i]))
for k in range(len(NAMED)):
    print("named", k, {key: (got["main"][key][k], got["head"][key][k], want[f"{key.split()[0]} entered"][k]) for key in job if key.endswith("mixed")})

# The hand calculation alone, on many more histories: how often does an omitted second quarter end further from the law than main's zero?
tally, worst, over = {}, {}, {}
for u in units(120000):
    year = 2026
    true = [c["q"][1] for c in u["claimants"]]
    law = unit_pay(u, true, year)
    kind = ("two claimants" if len(true) == 2 else "one claimant") + (", children" if u["kids"] else ", no children")
    for who in (["first"] if len(true) == 1 else ["first", "second", "both"]):
        gone = [who in ("both", "first") , who in ("both", "second")]
        now = unit_pay(u, [None if g else t for g, t in zip(gone, true)], year)
        old = unit_pay(u, [0 if g else t for g, t in zip(gone, true)], year)
        k = (kind, who + " omits")
        row = tally.setdefault(k, dict(all=0, moved=0, closer=0, further=0, exact=0, above=0))
        row["all"] += 1
        row["moved"] += now != old
        row["closer"] += abs(now - law) < abs(old - law)
        row["further"] += abs(now - law) > abs(old - law)
        row["exact"] += now == law and old != law
        row["above"] += now > law
        gap = abs(now - law) - abs(old - law)
        if gap > worst.get(k, (0,))[0]:
            worst[k] = (gap, old, now, law, u)
        if now - law > over.get(k, (0,))[0]:
            over[k] = (now - law, old, now, law, u)
for k, row in tally.items():
    print("hand", k, row)
for name, d in (("furthest", worst), ("most above the law", over)):
    for k, x in d.items():
        print(name, k, "by", x[0], "main", x[1], "now", x[2], "law", x[3], "kids", x[4]["kids"], [(c["q"], c["weeks"], c["earn"]) for c in x[4]["claimants"]])
print("losers", len(losers))
for x in losers[:120]:
    u = x[-1]
    print(x[0], "main", x[2], "now", x[3], "law", x[4], "hand", x[5], "kids", u["kids"], "omit", u["omit"], [(c["q"], c["weeks"], c["earn"]) for c in u["claimants"]])

# The commit's own two test files against main's formulas: which new cases fail without the change?
T = "policyengine_us/tests/policy/baseline/gov/states/ri/dlt/unemployment_insurance"
os.makedirs("/w/headtests", exist_ok=True)
for f in ("ri_ui.yaml", "ri_ui_monetarily_eligible.yaml"):
    shutil.copy(f"{trees['head']}/{T}/{f}", f"/w/headtests/{f}")
print("##### the commit's tests on main's formulas", flush=True)
code = f"""import sys
sys.path[:0] = [{CORE!r}, {trees['main']!r}]
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), ['/w/headtests/ri_ui.yaml', '/w/headtests/ri_ui_monetarily_eligible.yaml'], {{'verbose': False}}))"""
done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
print("\n".join(l for l in done.stdout.splitlines() if l.startswith(("FAILED", "E  ")) or "failed" in l or "passed" in l)[-6000:])
print("##### Python tests at the commit", flush=True)
py = [f"{T}/test_ri_ui_requalifying_amounts.py", "policyengine_us/tests/test_income_concept_parity.py", "policyengine_us/tests/test_state_benefit_railroad_income.py", "policyengine_us/tests/core/test_ssi_deeming_calculation_counts.py"]
py = [p for p in py if os.path.exists(f"{trees['head']}/{p}")]
print(py)
code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {trees['head']!r}]\nos.chdir({trees['head']!r})\nimport pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={trees['head']}', *{py!r}]))"
r = subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
print("SUMMARY python tests rc", r)
