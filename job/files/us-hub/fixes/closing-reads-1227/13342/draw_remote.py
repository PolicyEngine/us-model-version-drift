"""On a GitHub runner: draw Delaware couples, compare two commits of policyengine-us with every lawful split of the property tax. Prints counts and at most 200 rows."""
import json, os, pathlib, random, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
COMMITS = {"main": "5aa0ba7308b5c631de71f3cacd7db4906bbc879b", "now": "c2a213b17cd71a759d44efd306ce0a341dd899ea"}
YEARS = [2018, 2024, 2025, 2026, 2030]
N = 500
K = 21
WORK = pathlib.Path("/w/draw")
CAP = {2018: 10000, 2024: 10000, 2025: 40000, 2026: 40400, 2030: 10000}

SIDE = '''
import json, sys
sys.path[:0] = [CORE, TREE]
import numpy as np
import policyengine_us
from policyengine_us import CountryTaxBenefitSystem, Simulation
print("package", policyengine_us.__file__, flush=True)
SYSTEM = CountryTaxBenefitSystem()
def run(jobs, year):
    y = str(year); out = []
    for start in range(0, len(jobs), 2500):
        part = jobs[start:start + 2500]
        s = dict(people={}, marital_units={}, families={}, tax_units={}, spm_units={}, households={})
        sizes = []
        for h, (c, given) in enumerate(part):
            names = []
            for i, q in enumerate(c["people"]):
                n = f"h{h}_{i}"; names.append(n)
                d = {k: {y: v} for k, v in q.items()}
                if given is not None: d["de_itemized_deductions_indv"] = {y: given[i] if i < 2 else 0}
                s["people"][n] = d
            sizes.append(len(names))
            s["marital_units"][f"h{h}"] = {"members": names[:2]}
            for i, n in enumerate(names[2:]): s["marital_units"][f"h{h}_{i}"] = {"members": [n]}
            for e in ("families", "tax_units", "spm_units"): s[e][f"h{h}"] = {"members": names}
            s["tax_units"][f"h{h}"].update({k: {y: v} for k, v in c.get("unit", {}).items()})
            s["households"][f"h{h}"] = {"members": names, "state_code": {y: "DE"}}
        sim = Simulation(tax_benefit_system=SYSTEM, situation=s)
        tax = sim.calculate("de_income_tax", year); ind = sim.calculate("de_itemized_deductions_indv", year)
        sep = sim.calculate("de_files_separately", year); itemizes = sim.calculate("de_tax_unit_itemizes", year)
        cap = sim.calculate("salt_cap", year); unit = sim.calculate("de_itemized_deductions_unit", year)
        share = sim.calculate("de_itemized_deductions_allowed_share", year)
        eitc = sim.calculate("eitc", year); cdcc = sim.calculate("de_cdcc_potential", year)
        at = 0
        for h, size in enumerate(sizes):
            out.append(dict(tax=float(tax[h]), ind=[float(x) for x in ind[at:at + size]], sep=bool(sep[h]), itemizes=bool(itemizes[h]), cap=float(cap[h]), unit=float(unit[h]), share=float(share[h]), eitc=float(eitc[h]), cdcc=float(cdcc[h])))
            at += size
    return out
jobs = json.load(open(WORK + "/" + JOBS))
json.dump({y: run(j, int(y)) for y, j in jobs.items()}, open(WORK + "/" + OUT, "w"))
'''


def side(name, jobs, out):
    code = f"CORE, TREE, WORK, JOBS, OUT = {CORE!r}, {f'/w/tree-{name}'!r}, {str(WORK)!r}, {jobs!r}, {out!r}\n" + SIDE
    subprocess.run([sys.executable, "-I", "-B", "-c", code], check=True)
    return json.load(open(WORK / out))


def draw(rng, year):
    low = rng.random() < .45
    if low:
        w = [rng.choice([0, rng.randrange(3000, 45000)]), rng.randrange(3000, 45000)]
    elif rng.random() < .3:
        w = [rng.randrange(0, 200000), rng.randrange(350000, 650000)]
    else:
        w = [rng.randrange(5000, 150000), rng.randrange(5000, 250000)]
    rng.shuffle(w)
    kids = rng.choice([0, 0, 1, 2, 3])
    phased = year in (2025, 2026) and sum(w) > 560000
    half = 5000 if CAP[year] == 10000 or phased else 20000
    def paid(top): return rng.choice([rng.randrange(0, top), rng.randrange(0, top), round(rng.uniform(0, top), 2)])
    kind = rng.choice(["one", "one", "both", "both", "under", "child"])
    total = paid(int(half * 2.4))
    re = [0, 0]; child = 0
    if kind == "one": re[rng.randrange(2)] = total
    elif kind == "both": a = rng.random(); re = [round(total * a, 2), round(total * (1 - a), 2)]
    elif kind == "under": re = [paid(half), paid(half)]
    else: child = round(total * rng.random(), 2) if kids else 0; re[rng.randrange(2)] = round(total - child, 2)
    interest = [0, 0]
    if rng.random() < .35: interest[rng.randrange(2)] = rng.randrange(500, 15000)
    people = [dict(age=rng.randint(27, 70), employment_income=w[i], real_estate_taxes=re[i], deductible_mortgage_interest=interest[i]) for i in (0, 1)]
    for k in range(kids): people.append(dict(age=rng.randint(1, 15), is_tax_unit_dependent=True, real_estate_taxes=child if k == 0 else 0))
    c = dict(people=people, interest=interest)
    if kids and rng.random() < .3: c["unit"] = dict(tax_unit_childcare_expenses=rng.randrange(500, 6000))
    return c


def show(c):
    r = [f"{q['age']}y wages {q['employment_income']} tax paid {q['real_estate_taxes']} interest {q['deductible_mortgage_interest']}" for q in c["people"][:2]]
    return "; ".join(r) + f"; {len(c['people']) - 2} children" + (f" paid {c['people'][2]['real_estate_taxes']}" if len(c["people"]) > 2 else "") + f" {c.get('unit', '')}"


if __name__ == "__main__":
    WORK.mkdir(parents=True, exist_ok=True)
    for name, sha in COMMITS.items():
        tree = f"/w/tree-{name}"
        subprocess.run(["git", "init", "-q", tree], check=True)
        for tried in range(3):
            if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
            time.sleep(20)
        subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
        print(name, subprocess.run(["git", "-C", tree, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), flush=True)
    homes = {}
    for y in YEARS:
        rng = random.Random(1227 + y); homes[str(y)] = [draw(rng, y) for _ in range(N)]
    json.dump({y: [(c, None) for c in v] for y, v in homes.items()}, open(WORK / "jobs.json", "w"))
    main, now = side("main", "jobs.json", "main.json"), side("now", "jobs.json", "now.json")
    # every couple: the lawful splits of the property tax, up to half the couple's cap in each column
    grid, index = {}, {}
    for y, v in homes.items():
        grid[y], index[y] = [], []
        for i, c in enumerate(v):
            m, n = main[y][i], now[y][i]
            total = min(sum(q["real_estate_taxes"] for q in c["people"]), n["cap"]); limit = n["cap"] / 2
            lo, hi = max(total - limit, 0), min(limit, total)
            points = [lo + (hi - lo) * k / (K - 1) for k in range(K)] if hi - lo > .01 else [lo]
            for x in points:
                grid[y].append((c, [(x + c["interest"][0]) * n["share"], (total - x + c["interest"][1]) * n["share"]])); index[y].append((i, x))
    json.dump(grid, open(WORK / "grid.json", "w"))
    print("lawful splits run", {y: len(g) for y, g in grid.items()}, flush=True)
    law = side("now", "grid.json", "law.json")
    E = .5
    rows, table = [], {}
    for y, v in homes.items():
        best, worst = {}, {}
        for (i, x), r in zip(index[y], law[y]):
            if i not in best or r["tax"] < best[i][0]: best[i] = (r["tax"], x)
            worst[i] = max(worst.get(i, -1e18), r["tax"])
        t = table.setdefault(y, dict(couples=0, split_moves=0, main_split_over_half=0, now_split_over_half=0, sum_differs=0, tax_moves=0, tax_up=0, tax_down=0, main_below_every_lawful_tax=0, now_outside_lawful_taxes=0,
                                     now_is_cheapest=0, closer_to_cheapest=0, further_from_cheapest=0, cheapest_on_main_not_now=0, unmoved_above_cheapest=0, most_up=0, most_down=0, most_over_now=0, most_over_main=0))
        for i, c in enumerate(v):
            m, n = main[y][i], now[y][i]; L = best[i][0]; limit = n["cap"] / 2
            column = lambda r: max((r["ind"][k] / r["share"] - c["interest"][k]) for k in (0, 1))
            moved = max(abs(a - b) for a, b in zip(m["ind"], n["ind"])) > .02; d = n["tax"] - m["tax"]
            t["couples"] += 1; t["split_moves"] += moved
            t["main_split_over_half"] += column(m) > limit + .05; t["now_split_over_half"] += column(n) > limit + .05
            t["sum_differs"] += abs(sum(n["ind"]) - n["unit"]) > .05
            t["tax_moves"] += abs(d) > E; t["tax_up"] += d > E; t["tax_down"] += d < -E
            t["main_below_every_lawful_tax"] += m["tax"] < L - E
            t["now_outside_lawful_taxes"] += n["tax"] < L - E or n["tax"] > worst[i] + E
            t["now_is_cheapest"] += abs(n["tax"] - L) <= E
            a, b = abs(m["tax"] - L), abs(n["tax"] - L)
            t["closer_to_cheapest"] += b < a - E; t["further_from_cheapest"] += b > a + E
            t["cheapest_on_main_not_now"] += a <= E and b > E
            t["unmoved_above_cheapest"] += (not moved) and b > E
            t["most_up"] = max(t["most_up"], round(d, 2)); t["most_down"] = min(t["most_down"], round(d, 2))
            t["most_over_now"] = max(t["most_over_now"], round(n["tax"] - L, 2)); t["most_over_main"] = max(t["most_over_main"], round(m["tax"] - L, 2))
            if b > a + E: rows.append((round(b - a, 2), y, "main", round(m["tax"], 2), "now", round(n["tax"], 2), "cheapest lawful", round(L, 2), "highest lawful", round(worst[i], 2), "eitc", round(n["eitc"]), "care", round(n["cdcc"]), show(c)))
    for y, t in table.items(): print(y, json.dumps(t), flush=True)
    rows.sort(reverse=True)
    print("FURTHER FROM THE CHEAPEST LAWFUL TAX THAN ON MAIN:", len(rows), "sum", round(sum(r[0] for r in rows), 2))
    for r in rows[:120]: print(r)
    # the change's own Python tests and the state's income tax folder at the commit
    code = f"import sys, os\nsys.path[:0] = [{CORE!r}, '/w/tree-now']\nos.chdir('/w/tree-now')\nimport pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir=/w/tree-now', 'policyengine_us/tests/policy/baseline/gov/states/de/tax/income/deductions/itemized/test_de_itemized_deductions_allocation.py']))"
    print("python tests rc", subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode, flush=True)
    code = f"""import os, sys
sys.path[:0] = [{CORE!r}, '/w/tree-now']
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
T = '/w/tree-now/policyengine_us/tests/policy/baseline/gov/states/'
sys.exit(run_tests(CountryTaxBenefitSystem(), [T + 'de', T + 'tax/income/state_itemized_deductions.yaml'], {{'verbose': False}}))"""
    print("Delaware folder rc", subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode, flush=True)
