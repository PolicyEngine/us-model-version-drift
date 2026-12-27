"""On a GitHub runner: Missouri child care families at the funding limits, on two commits of policyengine-us. Prints counts and at most 200 rows."""
import json, os, pathlib, random, subprocess, sys, time

HEAD, MAIN = "043bac1ee73ed181fb1ea156613806fdc05d6b26", "bb65f3299f2d394bbd9fa65bbffcdb965125ffa8"
WORK = pathlib.Path("/w/draw"); WORK.mkdir(parents=True, exist_ok=True)
CORE = next(p for p in sys.path if "/runtime/core-" in p)
FPG = {2025: (15650, 5500), 2026: (15960, 5680)}
LIMITS = [(150, 1, .8), (185, .8, .6), (215, .6, .5)]
rng = random.Random(13348)
PROBE = "# Expected amounts are worked out by hand from the state's workbooks, chart and manual.\n- name: P01 two persons at 2,643.83 a month, Traditional on the November 2025 chart (up to 2,644)\n  period: 2025\n  absolute_error_margin: 0.01\n  input: &two\n    people:\n      a: &adult {age: 32, employment_income: 31_726, immigration_status: CITIZEN, weekly_hours_worked: 35}\n      k: &infant {age: 1, is_tax_unit_dependent: true, immigration_status: CITIZEN, childcare_hours_per_day: 8, childcare_attending_days_per_month: 20, mo_ccs_provider_type: LICENSED_CENTER}\n    tax_units: {t: {members: [a, k]}}\n    spm_units: {s: {members: [a, k], mo_ccs_enrolled: true, spm_unit_pre_subsidy_childcare_expenses: 30_000}}\n    households: {h: {members: [a, k], state_code: MO, county: JACKSON_COUNTY_MO}}\n  output:\n    mo_ccs: {2025-10: 1416, 2025-11: 1820, 2025-12: 1820}\n- name: P02 two persons at 2,644.00 a month, the chart's Traditional limit itself\n  period: 2025\n  absolute_error_margin: 0.01\n  input:\n    <<: *two\n    people: {a: {<<: *adult, employment_income: 31_728}, k: *infant}\n  output:\n    mo_ccs: {2025-11: 1820}\n- name: P03 two persons at 3,260.67 a month, Transitional Level 1 on the chart (up to 3,261)\n  period: 2025\n  absolute_error_margin: 0.01\n  input:\n    <<: *two\n    people: {a: {<<: *adult, employment_income: 39_128}, k: *infant}\n  output:\n    mo_ccs: {2025-11: 1416}\n- name: P04 the Traditional award that the family holds until its next recertification\n  period: 2025\n  absolute_error_margin: 0.01\n  input:\n    <<: *two\n    spm_units: {s: {members: [a, k], mo_ccs_enrolled: true, mo_ccs_assigned_fee_tier: {2025-01: 7}, spm_unit_pre_subsidy_childcare_expenses: 30_000}}\n  output:\n    mo_child_care_subsidies: 17_700\n- name: P05 four persons, two earners with cents, together exactly 150 percent (48,225.00)\n  period: 2025\n  absolute_error_margin: 0.01\n  input: &four\n    people:\n      a: {<<: *adult, employment_income: 10_317.24}\n      b: {<<: *adult, employment_income: 37_907.76}\n      k: *infant\n      j: {age: 9, is_tax_unit_dependent: true, immigration_status: CITIZEN}\n    tax_units: {t: {members: [a, b, k, j]}}\n    spm_units: {s: {members: [a, b, k, j], mo_ccs_enrolled: true, spm_unit_pre_subsidy_childcare_expenses: 30_000}}\n    households: {h: {members: [a, b, k, j], state_code: MO, county: JACKSON_COUNTY_MO}}\n  output:\n    mo_ccs: {2025-11: 1820}\n- name: P06 the same four persons with one earner at 48,225.00\n  period: 2025\n  absolute_error_margin: 0.01\n  input:\n    <<: *four\n    people:\n      a: {<<: *adult, employment_income: 48_225}\n      b: {<<: *adult, employment_income: 0}\n      k: *infant\n      j: {age: 9, is_tax_unit_dependent: true, immigration_status: CITIZEN}\n  output:\n    mo_ccs: {2025-11: 1820}\n- name: P07 four persons, unmarried partners in two tax units, 4,018.83 a month (chart up to 4,019)\n  period: 2025\n  absolute_error_margin: 0.01\n  input:\n    <<: *four\n    people:\n      a: {<<: *adult, employment_income: 20_000}\n      b: {<<: *adult, employment_income: 28_226}\n      k: *infant\n      j: {age: 9, is_tax_unit_dependent: true, immigration_status: CITIZEN}\n    tax_units: {t: {members: [a, k, j]}, u: {members: [b]}}\n  output:\n    mo_ccs: {2025-11: 1820}\n- name: P08 two persons in 2026 at 2,705.08 a month, Transitional Level 1 on the chart\n  period: 2026\n  absolute_error_margin: 0.01\n  input:\n    <<: *two\n    people: {a: {<<: *adult, employment_income: 32_461}, k: *infant}\n  output:\n    mo_ccs: {2026-02: 1416}\n- name: P09 protective child, St. Louis County group home, continuing provider, 2024 rate 78.75\n  period: 2025\n  absolute_error_margin: 0.01\n  input: &foster\n    people:\n      a: {<<: *adult, employment_income: 24_000}\n      k: {<<: *infant, age: 8, is_in_foster_care: true, mo_ccs_provider_type: GROUP_HOME, mo_ccs_continuing_provider: true}\n    tax_units: {t: {members: [a, k]}}\n    spm_units: {s: {members: [a, k], mo_ccs_enrolled: true, spm_unit_pre_subsidy_childcare_expenses: 30_000}}\n    households: {h: {members: [a, k], state_code: MO, county: ST_LOUIS_COUNTY_MO}}\n  output:\n    mo_ccs_maximum_daily_benefit: {2025-09: [0, 78.75], 2025-10: [0, 78.75]}\n- name: P10 Howard County licensed center, one child's provider continuing and the sibling's not\n  period: 2025\n  absolute_error_margin: 0.01\n  input:\n    people:\n      a: {<<: *adult, employment_income: 24_000}\n      k: {<<: *infant, mo_ccs_continuing_provider: true}\n      j: *infant\n    tax_units: {t: {members: [a, k, j]}}\n    spm_units: {s: {members: [a, k, j], mo_ccs_enrolled: true, spm_unit_pre_subsidy_childcare_expenses: 60_000}}\n    households: {h: {members: [a, k, j], state_code: MO, county: HOWARD_COUNTY_MO}}\n  output:\n    mo_ccs_maximum_daily_benefit: {2025-09: [0, 90, 90], 2025-10: [0, 90, 71.6]}\n    # (90 + 71.6) * 20 less two fees of 100\n    mo_ccs: {2025-11: 3032}\n- name: P10b in 2027, Howard County licensed center, one child's provider continuing and the sibling's not\n  period: 2027\n  absolute_error_margin: 0.01\n  input:\n    people:\n      a: {<<: *adult, employment_income: 24_000}\n      k: {<<: *infant, mo_ccs_continuing_provider: true}\n      j: *infant\n    tax_units: {t: {members: [a, k, j]}}\n    spm_units: {s: {members: [a, k, j], mo_ccs_enrolled: true, spm_unit_pre_subsidy_childcare_expenses: 60_000}}\n    households: {h: {members: [a, k, j], state_code: MO, county: HOWARD_COUNTY_MO}}\n  output:\n    mo_ccs_maximum_daily_benefit: {2027-06: [0, 90, 71.6]}\n- name: P11 the new rate is higher, so a continuing provider gets the new rate\n  period: 2025\n  absolute_error_margin: 0.01\n  input:\n    <<: *two\n    people: {a: {<<: *adult, employment_income: 24_000}, k: {<<: *infant, mo_ccs_continuing_provider: true}}\n  output:\n    mo_ccs_maximum_daily_benefit: {2025-11: [0, 96]}\n    mo_ccs: {2025-11: 1820}\n- name: P12 a child without status gets nothing, continuing provider or not\n  period: 2025\n  input:\n    <<: *two\n    people: {a: {<<: *adult, employment_income: 24_000}, k: {<<: *infant, immigration_status: UNDOCUMENTED, mo_ccs_continuing_provider: true}}\n  output:\n    mo_ccs: {2025-11: 0}\n- name: P13 an entry made for August 2025 only stays in force later\n  period: 2025\n  absolute_error_margin: 0.01\n  input:\n    people:\n      a: {<<: *adult, employment_income: 24_000}\n      k: {<<: *infant, mo_ccs_continuing_provider: {2025-08: true}}\n    tax_units: {t: {members: [a, k]}}\n    spm_units: {s: {members: [a, k], mo_ccs_enrolled: true, spm_unit_pre_subsidy_childcare_expenses: 30_000}}\n    households: {h: {members: [a, k], state_code: MO, county: HOWARD_COUNTY_MO}}\n  output:\n    mo_ccs_maximum_daily_benefit: {2025-08: [0, 90], 2025-10: [0, 90], 2025-12: [0, 90]}\n- name: P14 a grandmother on SSI in the home and an ordinary low income, nothing moves\n  period: 2025\n  absolute_error_margin: 0.01\n  input:\n    people:\n      a: {<<: *adult, employment_income: 24_000}\n      g: {age: 70, immigration_status: CITIZEN, receives_ssi: true}\n      k: *infant\n    tax_units: {t: {members: [a, g, k]}}\n    spm_units: {s: {members: [a, g, k], mo_ccs_enrolled: true, spm_unit_pre_subsidy_childcare_expenses: 30_000}}\n    households: {h: {members: [a, g, k], state_code: MO, county: JACKSON_COUNTY_MO}}\n  output:\n    mo_ccs: {2025-11: 1820}\n- name: P15 child on SSI in half-time care, Warren County, 30.80 x 0.75 x 1.25\n  period: 2025\n  absolute_error_margin: 0.0001\n  input:\n    <<: *two\n    people: {a: {<<: *adult, employment_income: 24_000}, k: {<<: *infant, age: 8, childcare_hours_per_day: 4, receives_ssi: true, mo_ccs_provider_type: REGISTERED_CENTER, mo_ccs_continuing_provider: true}}\n    households: {h: {members: [a, k], state_code: MO, county: WARREN_COUNTY_MO}}\n  output:\n    mo_ccs_maximum_daily_benefit: {2025-11: [0, 28.875]}\n"

def fam(year, size, wages, **k):
    return dict(year=year, size=size, wages=wages, **k)

sets = {}
# A: two earners whose wages, in cents, add up to exactly the yearly limit
for year in (2025, 2026):
    rows = []
    for size in (3, 4, 5, 6):
        g = FPG[year][0] + (size - 1) * FPG[year][1]
        for pct, hi, lo in LIMITS:
            total = g * pct
            for _ in range(120):
                a = rng.randrange(100000, total - 100000)
                rows.append(fam(year, size, [a / 100, (total - a) / 100], pct=pct, right=hi, kind="two earners at the limit"))
            rows.append(fam(year, size, [total / 100, 0], pct=pct, right=hi, kind="one earner at the limit"))
            for c in (-100, -1, 1, 100):
                rows.append(fam(year, size, [(total + c) / 100, 0], pct=pct, right=hi if c < 0 else lo, kind=f"one earner {c:+d} cents"))
    sets[f"A{year}"] = rows
# B: every whole yearly dollar between just below the exact limit and just above the chart's limit
for year in (2025, 2026):
    rows = []
    for size in range(2, 13):
        g = FPG[year][0] + (size - 1) * FPG[year][1]
        for pct, hi, lo in LIMITS:
            base = g * pct / 100
            for d in range(-9, 16):
                rows.append(fam(year, size, [int(base) + d, 0], pct=pct, kind="whole dollars"))
    sets[f"B{year}"] = rows
# C: ordinary families all over the state, provider entry left out or false
rows = []
import itertools
COUNTIES = "JACKSON ST_LOUIS HOWARD WARREN GREENE BOONE ANDREW LAFAYETTE CASS COLE DEKALB ADAIR TEXAS FRANKLIN".split()
TYPES = "REGISTERED_CENTER SIX_OR_FEWER LICENSED_CENTER LICENSED_FAMILY_HOME GROUP_HOME".split()
for i in range(900):
    size = rng.randint(2, 5)
    rows.append(fam(2025, size, [rng.randrange(0, 9000000) / 100, 0], county=rng.choice(COUNTIES), type=rng.choice(TYPES), age=rng.choice([1, 3, 8]), hours=rng.choice([2, 4, 8]),
                    foster=rng.random() < .15, disabled=rng.random() < .2, cont=rng.random() < .5, kind="statewide"))
sets["C2025"] = rows
json.dump(sets, open(WORK / "sets.json", "w"))

SIDE = '''
import json, sys
sys.path[:0] = [CORE, TREE]
import policyengine_us, numpy as np
from policyengine_us import Simulation
print("package", policyengine_us.__file__, flush=True)
sets = json.load(open(WORK + "/sets.json")); out = {}
MONTHS = {"A2025": ["2025-11"], "A2026": ["2026-02"], "B2025": ["2025-10", "2025-11"], "B2026": ["2026-02"], "C2025": ["2025-09", "2025-10", "2025-12"]}
def build(part):
    s = dict(people={}, tax_units={}, spm_units={}, households={})
    for h, f in enumerate(part):
        y = str(f["year"]); names = []
        two = f["wages"][1] > 0
        for i, w in enumerate(f["wages"][:2 if two else 1]):
            n = f"h{h}a{i}"; names.append(n)
            s["people"][n] = dict(age={y: 32}, employment_income={y: w}, immigration_status={y: "CITIZEN"}, weekly_hours_worked={y: 35})
        for i in range(f["size"] - len(names)):
            n = f"h{h}k{i}"; names.append(n)
            d = dict(age={y: f.get("age", 1) if i == 0 else 10}, is_tax_unit_dependent={y: True}, immigration_status={y: "CITIZEN"})
            if i == 0:
                d.update(childcare_hours_per_day={y: f.get("hours", 8)}, childcare_attending_days_per_month={y: 20}, is_in_foster_care={y: f.get("foster", False)}, is_disabled={y: f.get("disabled", False)},
                         mo_ccs_provider_type={y: f.get("type", "LICENSED_CENTER")})
                if HAS and FLAG and f.get("cont"): d["mo_ccs_continuing_provider"] = {y: True}
            s["people"][n] = d
        s["tax_units"][f"t{h}"] = dict(members=names)
        s["spm_units"][f"s{h}"] = dict(members=names, mo_ccs_enrolled={y: True}, spm_unit_pre_subsidy_childcare_expenses={y: 40000})
        s["households"][f"h{h}"] = dict(members=names, state_code={y: "MO"}, county={y: f.get("county", "JACKSON") + "_COUNTY_MO"})
    return s
for FLAG in (False, True):
    for name, rows in sets.items():
        if FLAG and name != "C2025": continue
        got = {m: [[], [], []] for m in MONTHS[name]}
        for start in range(0, len(rows), 600):
            sim = Simulation(situation=build(rows[start:start + 600]))
            for m in MONTHS[name]:
                for j, v in enumerate(("mo_ccs", "mo_ccs_copay", "mo_ccs_adjusted_income")): got[m][j] += [float(x) for x in sim.calculate(v, m)]
            if start == 0: print(name, "fpg", sorted({(r["size"], float(x)) for r, x in zip(rows, sim.calculate("spm_unit_fpg", str(rows[0]["year"])))})[:4], flush=True)
        out[name + ("+flag" if FLAG else "")] = got
json.dump(out, open(WORK + "/" + NAME + ".json", "w"))
'''

def tree(sha, name):
    t = f"/w/tree-{name}"
    subprocess.run(["git", "init", "-q", t], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", t, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(20)
    subprocess.run(["git", "-C", t, "checkout", "-q", "FETCH_HEAD"], check=True)
    print(name, subprocess.run(["git", "-C", t, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), flush=True)
    return t

trees = {"head": tree(HEAD, "head"), "main": tree(MAIN, "main")}
for name, t in trees.items():
    code = f"CORE, TREE, WORK, NAME, HAS = {CORE!r}, {t!r}, {str(WORK)!r}, {name!r}, {name == 'head'}\n" + SIDE
    subprocess.run([sys.executable, "-I", "-B", "-c", code], check=True)
H, M = (json.load(open(WORK / f"{n}.json")) for n in ("head", "main"))
SHARE = {100: 1, 150: .8, 175: .6, 200: .5}
near = lambda a, b: abs(a - b) < .05
printed = 0
for name in ("A2025", "A2026"):
    m = "2025-11" if name == "A2025" else "2026-02"; rows = sets[name]; c = {}; lost = []
    for r, h, mm, fee, inc in zip(rows, H[name][m][0], M[name][m][0], H[name][m][1], H[name][m][2]):
        gross = 1920 - fee; key = (r["kind"], r["size"], r["pct"]); k = c.setdefault(key, dict(n=0, main_right_now_wrong=0, main_wrong_now_right=0, both_wrong=0, both_right=0))
        a, b = near(mm, r["right"] * gross), near(h, r["right"] * gross); k["n"] += 1
        k["both_right" if a and b else "main_right_now_wrong" if a else "main_wrong_now_right" if b else "both_wrong"] += 1
        if a and not b: lost.append((r["size"], r["pct"], r["wages"], "income", inc, "main", round(mm, 2), "now", round(h, 2)))
    print("==", name, m); [print(k, v) for k, v in c.items() if "two" in k[0] or v["both_right"] != v["n"]]
    tot = {}
    for k, v in c.items():
        for q, x in v.items(): tot.setdefault(k[0], {}).setdefault(q, 0); tot[k[0]][q] += x
    print("TOTAL", tot)
    for x in lost[:12]: print("  loses", x)
for name, months in (("B2025", ("2025-10", "2025-11")), ("B2026", ("2026-02",))):
    for m in months:
        rows = sets[name]; tot = {}; lost = []; won = []
        for r, h, mm, fee, inc in zip(rows, H[name][m][0], M[name][m][0], H[name][m][1], H[name][m][2]):
            chart = SHARE.get(round(fee)); 
            if chart is None: tot["other fee"] = tot.get("other fee", 0) + 1; continue
            law = chart * (1920 - fee); a, b = near(mm, law), near(h, law)
            k = "same" if near(h, mm) else "main as chart, now not" if a and not b else "now as chart, main not" if b and not a else "both off, moved"
            tot[k] = tot.get(k, 0) + 1
            if k.startswith("main as"): lost.append((r["size"], r["pct"], r["wages"][0], "a month", round(inc, 2), "fee", fee, "main", round(mm, 2), "now", round(h, 2)))
            if k.startswith("now as"): won.append((r["size"], r["pct"], r["wages"][0], "a month", round(inc, 2), "main", round(mm, 2), "now", round(h, 2)))
        print("==", name, m, tot)
        for x in lost[:40]: print("  loses", x)
        for x in won[:12]: print("  gains", x)
rows = sets["C2025"]
for tag in ("C2025", "C2025+flag"):
    for m in ("2025-09", "2025-10", "2025-12"):
        d = [(r, a, b) for r, a, b in zip(rows, H[tag][m][0], M["C2025"][m][0])]
        print("==", tag, m, "families", len(d), "paid on main", sum(b > 0 for _, a, b in d), "higher now", sum(a > b + .005 for _, a, b in d), "lower now", sum(a < b - .005 for _, a, b in d), "foster with entry moved", sum(abs(a - b) > .005 for r, a, b in d if r["foster"] and r["cont"]))
# the change's own new cases on main
import shutil
own = "policyengine_us/tests/policy/baseline/gov/states/mo/dese/ccs/mo_child_care_subsidies.yaml"
text = open(f"{trees['head']}/{own}").read()
open(f"{trees['main']}/{own}", "w").write(text)
open(f"{trees['main']}/{own}".replace(".yaml", "_plain.yaml"), "w").write("\n".join(l for l in text.splitlines() if "mo_ccs_continuing_provider" not in l) + "\n")
import re
for name in trees:
    p = PROBE if name == "head" else re.sub(r", mo_ccs_continuing_provider: (\{[^}]*\}|true)", "", PROBE)
    open(f"{trees[name]}/policyengine_us/tests/policy/probe.yaml", "w").write(p)
for name, files in (("main", [own, own.replace(".yaml", "_plain.yaml"), "policyengine_us/tests/policy/probe.yaml"]), ("head", ["policyengine_us/tests/policy/probe.yaml", "policyengine_us/tests/policy/baseline/gov/states/mo/dese/ccs"])):
    t = trees[name]
    for f in files:
        code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {t!r}]
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({t!r}, {f!r})], {{'verbose': False}}))"""
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
        keep = [l[:300] for l in (done.stdout + done.stderr).splitlines() if any(w in l for w in ("passed", "failed", "differs", "not find", "Test '"))]
        print("## YAML on", name, f.split("/")[-1], "rc", done.returncode); [print("  ", l) for l in keep[-45:]]
