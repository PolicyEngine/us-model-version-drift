"""On a GitHub runner: drawn New York homes at the branch's last main commit and at the branch's head, and main's formula check on the branch's formulas."""
import json, os, pathlib, random, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
BASE, HEAD, MAIN = "8d9e212d3ee96b13511a7a4bd53032e42ea135aa", "37f43ef78431406b1573921b4bfa048f0b65610f", "94a20473f0bdd348988abac716866786778ceee9"
W = pathlib.Path("/w/three"); W.mkdir(exist_ok=True)

def tree(sha):
    d = W / sha[:8]
    if not d.exists():
        subprocess.run(["git", "init", "-q", str(d)], check=True)
        for tried in range(3):
            if not subprocess.run(["git", "-C", str(d), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
                break
            time.sleep(20)
        subprocess.run(["git", "-C", str(d), "checkout", "-q", "FETCH_HEAD"], check=True)
        print("tree", sha[:10], subprocess.run(["git", "-C", str(d), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), flush=True)
    return d

WORK = r'''
import json, os, random, sys, time
sys.path[:0] = [CORE, TREE]; os.chdir(TREE)
import numpy as np
from policyengine_us import Simulation
OUT = ["income_tax", "ny_income_tax", "nyc_income_tax", "ny_college_tuition_credit"]; FLAG = ["tax_unit_itemizes", "ny_itemizes"]
AMOUNTS = ["employment_income", "self_employment_income", "long_term_capital_gains", "deductible_mortgage_interest", "real_estate_taxes", "charitable_cash_donations", "other_medical_expenses", "qualified_tuition_expenses"]

def adult(r, y, scale):
    p = {a: 0 for a in AMOUNTS}; p["age"] = r.randint(26, 74); p["is_full_time_student"] = False
    p["employment_income"] = r.choice([0, 1, 1, 1, 1]) * round(scale * r.random())
    if r.random() < .12: p["self_employment_income"] = r.randint(500, 90_000)
    if r.random() < .15: p["long_term_capital_gains"] = r.randint(100, 60_000)
    return p

def ordinary(n, y, seed):
    r = random.Random(seed); homes = []
    for i in range(n):
        scale = r.choice([40_000, 90_000, 160_000, 300_000, 900_000]); a = adult(r, y, scale); people = [a]
        if r.random() < .5: people.append(adult(r, y, scale))
        if r.random() < .6:
            a["deductible_mortgage_interest"] = r.randint(0, 32_000); a["real_estate_taxes"] = r.randint(1_000, 22_000)
        if r.random() < .5: a["charitable_cash_donations"] = r.randint(50, 12_000)
        if r.random() < .3: a["other_medical_expenses"] = r.randint(100, 25_000)
        for k in range(r.choice([0, 0, 1, 1, 2, 3])):
            c = {a_: 0 for a_ in AMOUNTS}; c["age"] = r.randint(1, 22); c["is_full_time_student"] = c["age"] >= 18
            if c["age"] >= 18: c["qualified_tuition_expenses"] = r.choice([0, r.randint(100, 4_000), r.randint(4_000, 20_000)])
            people.append(c)
        if r.random() < .08: a["qualified_tuition_expenses"] = r.randint(200, 9_000)
        homes.append({"units": [people], "couple": len(people) > 1 and people[1]["age"] > 25, "nyc": r.random() < .5})
    return homes

def pairs(n, y, seed):
    r = random.Random(seed); homes = []
    for i in range(n):
        scale = r.choice([60_000, 120_000, 250_000]); a, b = adult(r, y, scale), adult(r, y, scale)
        for p, chance in ((a, .7), (b, .4)):
            if r.random() < chance: p["deductible_mortgage_interest"] = r.randint(0, 24_000); p["real_estate_taxes"] = r.randint(1_000, 12_000)
        homes.append({"units": [[a], [b]], "couple": True, "nyc": r.random() < .5})
    return homes

def simulate(homes, y, status=None, entries=None):
    s = {k: {} for k in ("people", "tax_units", "marital_units", "families", "spm_units", "households")}
    for i, h in enumerate(homes):
        everyone = []
        for u, people in enumerate(h["units"]):
            names = []
            for k, p in enumerate(people):
                name = f"p{i}_{u}_{k}"; names.append(name); s["people"][name] = {a: {y: v} for a, v in p.items()}
            t = {"members": names}
            if status: t["filing_status"] = {y: status}
            for a, v in (entries or {}).items(): t[a] = {y: v}
            s["tax_units"][f"t{i}_{u}"] = t; everyone += names
        heads = [f"p{i}_0_0", f"p{i}_1_0" if len(h["units"]) > 1 else f"p{i}_0_1"] if h["couple"] else [f"p{i}_0_0"]
        s["marital_units"][f"m{i}"] = {"members": heads}
        for name in everyone:
            if name not in heads: s["marital_units"][f"m{name}"] = {"members": [name]}
        s["families"][f"f{i}"] = {"members": everyone}; s["spm_units"][f"s{i}"] = {"members": everyone}
        s["households"][f"h{i}"] = {"members": everyone, "state_code": {y: "NY"}, "in_nyc": {y: h["nyc"]}}
    sim = Simulation(situation=s); t0 = time.time(); sim.calculate("tax_unit_itemizes", y); t1 = time.time(); sim.calculate("ny_itemizes", y); t2 = time.time()
    res = {v: [round(float(x), 2) for x in np.asarray(sim.calculate(v, y))] for v in OUT + FLAG}
    print(f"   {y} {len(homes)} homes: tax_unit_itemizes {t1 - t0:.1f} s, then ny_itemizes {t2 - t1:.1f} s, all {time.time() - t0:.1f} s", flush=True)
    return res

if WHAT == "ask": print("NEW ENTRY", flush=True)
answers = {}
for y in (2017, 2019, 2025, 2026):
    answers[f"ordinary {y}"] = simulate(ordinary(1200, y, y), y)
    answers[f"pairs {y}"] = simulate(pairs(150, y, 7 + y), y, status="SEPARATE")
    answers[f"pairs, blank filled with false {y}"] = simulate(pairs(150, y, 7 + y), y, status="SEPARATE", entries={"separate_filer_itemizes": False})
    if WHAT == "head":
        answers[f"ordinary, credit chosen {y}"] = simulate(ordinary(1200, y, y), y, entries={"ny_elects_tuition_credit_when_itemizing": True})
    if y == 2025: json.dump(ordinary(1200, y, y), open(f"/w/three/homes{y}.json", "w"))
json.dump(answers, open(f"/w/three/{WHAT}.json", "w"))
'''
for what, sha in (("base", BASE), ("head", HEAD)):
    d = tree(sha); print("#####", what, sha, flush=True)
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"CORE, TREE, WHAT = {CORE!r}, {str(d)!r}, {what!r}\n" + WORK]).returncode
    print("ended with", r, flush=True)
try:
    old, new = (json.load(open(W / f"{w}.json")) for w in ("base", "head"))
    total = lambda a, i: a["income_tax"][i] + a["ny_income_tax"][i] + a["nyc_income_tax"][i]
    state = lambda a, i: a["ny_income_tax"][i] + a["nyc_income_tax"][i]
    for group in old:
        o, n = old[group], new[group]; k = range(len(o["income_tax"]))
        moved = [i for i in k if abs(total(o, i) - total(n, i)) > 1 or o["ny_itemizes"][i] != n["ny_itemizes"][i] or o["tax_unit_itemizes"][i] != n["tax_unit_itemizes"][i]]
        print(f"## {group}: {len(moved)} of {len(k)} returns move; tax up {sum(total(n, i) > total(o, i) + 1 for i in moved)}, down {sum(total(n, i) < total(o, i) - 1 for i in moved)}; sum {sum(total(n, i) - total(o, i) for i in moved):.0f}; NY itemizers {sum(o['ny_itemizes'])} -> {sum(n['ny_itemizes'])}; federal {sum(o['tax_unit_itemizes'])} -> {sum(n['tax_unit_itemizes'])}")
        for i in moved[:6]:
            print("   ", i, {v: (o[v][i], n[v][i]) for v in o if o[v][i] != n[v][i]})
    for y in (2017, 2019, 2025, 2026):
        a, b = new[f"ordinary {y}"], new[f"ordinary, credit chosen {y}"]; k = range(len(a["income_tax"]))
        better = [i for i in k if state(b, i) < state(a, i) - 1]; worse = [i for i in k if state(b, i) > state(a, i) + 1]
        print(f"## the third choice {y}: {sum(a['ny_itemizes'])} itemize for New York; the credit instead of the tuition deduction is cheaper for {len(better)} (mean {sum(state(a, i) - state(b, i) for i in better) / max(1, len(better)):.0f}, most {max([state(a, i) - state(b, i) for i in better], default=0):.0f}), dearer for {len(worse)}")
        f, g = new[f"pairs {y}"], new[f"pairs, blank filled with false {y}"]; k = range(len(f["income_tax"])); q = [i for i in k if abs(total(f, i) - total(g, i)) > 1]
        print(f"## head, pairs {y}: a stored false of separate_filer_itemizes moves {len(q)} of {len(k)} returns, tax up {sum(total(g, i) > total(f, i) + 1 for i in q)}, down {sum(total(g, i) < total(f, i) - 1 for i in q)}, sum {sum(total(g, i) - total(f, i) for i in q):.0f}")
except Exception as e:
    print("comparison failed", repr(e))
m, h = tree(MAIN), tree(HEAD)
names = subprocess.run(["git", "-C", str(h), "ls-files", "policyengine_us/variables"], capture_output=True, text=True).stdout.split()
CHANGED = """policyengine_us/variables/gov/irs/credits/claim_of_right/income_tax_if_claiming_claim_of_right_credit.py
policyengine_us/variables/gov/irs/credits/claim_of_right/income_tax_if_claiming_claim_of_right_deduction.py
policyengine_us/variables/gov/irs/income/taxable_income/deductions/tax_unit_itemizes.py
policyengine_us/variables/gov/local/ny/nyc/tax/income/credits/household/nyc_household_credit.py
policyengine_us/variables/gov/states/ny/tax/income/credits/college_tuition/ny_college_tuition_credit_eligible.py
policyengine_us/variables/gov/states/ny/tax/income/credits/college_tuition/ny_elects_tuition_credit_when_itemizing.py
policyengine_us/variables/gov/states/ny/tax/income/credits/ny_household_credit_potential.py
policyengine_us/variables/gov/states/ny/tax/income/ny_allowable_college_tuition_expenses.py
policyengine_us/variables/gov/states/ny/tax/income/ny_tax_unit_is_required_to_file.py
policyengine_us/variables/gov/states/ny/tax/income/taxable_income/deductions/itemized/ny_college_tuition_deduction.py
policyengine_us/variables/gov/states/ny/tax/income/taxable_income/deductions/itemized/ny_itemized_election_applies.py
policyengine_us/variables/gov/states/ny/tax/income/taxable_income/deductions/itemized/ny_itemizes.py
policyengine_us/variables/gov/states/ny/tax/income/taxable_income/ny_deductions.py
policyengine_us/variables/household/demographic/tax_unit/separate_filer_itemizes.py""".split()
for f in CHANGED:
    (m / f).write_text((h / f).read_text())
git = ["git", "-C", str(m), "-c", "user.name=t", "-c", "user.email=t@example.com"]
subprocess.run([*git, "add", "-A"], check=True); subprocess.run([*git, "commit", "-q", "-m", "overlay"], check=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--no-deps", "--target", "/w/three/core359", "policyengine-core==3.59.0"])
c = subprocess.run([sys.executable, "-c", f"import sys\nsys.path.insert(0, '/w/three/core359')\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {MAIN!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"], cwd=m, capture_output=True, text=True)
text = c.stdout + c.stderr; print("##### formula check: ended with", c.returncode, "lines", text.count("\n")); print(text[:2500]); print("...\n" + text[-3500:])
print("DONE")
