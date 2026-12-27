"""On a GitHub runner, one calculation at a time: made-up North Dakota homes on main, on the commit before and on the new commit, against amounts worked out here from the manual.
Prints counts, hand homes and at most 200 homes that are further from the law than on main."""
import collections, json, math, os, pathlib, random, shutil, subprocess, sys, tempfile, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
D = pathlib.Path(os.environ["PROBEDIR"])
NEED = [None, [523, 739, 962, 1175, 1393, 1612, 1830]]  # 400-19-110-05, one caretaker, from October 2025
M26 = ["2026-03", "2026-04", "2026-06", "2026-08", "2026-11", "2027-02"]
SHARE = lambda m: .5 if int(m[5:]) <= 6 else .35 if int(m[5:]) <= 9 else .25


def pay(x):
    x = math.floor(x + 1e-6); return x if x >= 10 else 0


def care_law(h, month, payer):
    """The manual: 105-40-55 for his income, 105-25 and 110-20 for hers. Children of both have two able parents at home and stay out."""
    work = lambda w: max(w - max(180, .27 * w), 0) if w else 0
    care = 0 if h["ccap"] else h["care"]
    his = max(work(h["he"]) + h["he_other"] - NEED[1][h["common"]] - h["he_pays"] - h["premium"] - (care if payer == "he" else 0), 0)
    hers = work(h["she"]) * (1 - SHARE(month)) + h["she_other"]
    need = NEED[1][h["hers"]]
    if round(his + hers, 4) >= need: return 0
    return pay(need - max(his + hers - (care if payer == "she" else 0) - h["she_pays"], 0))


def care_home(r, i):
    who = r.choice(["he", "he", "she", "both", "both"]); cents = lambda a, b: round(r.uniform(a, b), r.choice([0, 0, 2]))
    h = dict(kind="care", who=who, hers=r.choice([1, 1, 2, 2, 3]), common=r.choice([0, 0, 1]), care=cents(40, 900), ccap=100 if r.random() < .1 else 0,
             he=cents(300, 3600) if who != "she" else 0, she=cents(100, 2200) if who != "he" else 0, he_other=0, she_other=0, he_pays=0, she_pays=0, premium=0)
    if r.random() < .3:
        h[r.choice(["he_other", "she_other"])] = cents(30, 700)
    if r.random() < .2: h["he_pays"] = cents(50, 400)
    elif r.random() < .1: h["she_pays"] = cents(50, 300)
    if r.random() < .2: h["premium"] = cents(30, 300)
    people = [dict(age=30, employment_income_before_lsr=h["she"], miscellaneous_income=h["she_other"], child_support_expense=h["she_pays"]),
              dict(age=33, employment_income_before_lsr=h["he"], miscellaneous_income=h["he_other"], child_support_expense=h["he_pays"], other_health_insurance_premiums=h["premium"])]
    people = [{k: v if k == "age" else round(v * 12, 2) for k, v in p.items()} for p in people]
    kids = [(1, 99)] * h["hers"] + [(1, 2)] * h["common"]
    people += [dict(age=r.randint(6, 12) if k[1] == 99 else r.randint(1, 5), ids=k) for k in kids]
    return dict(h, people=people, returns=[list(range(len(people)))], couples=[[0, 1]], unit=dict(nd_tanf_work_child_care_expenses=h["care"], nd_ccap=h["ccap"]))


def asset_home(r, i, sort):
    """A mother with one to three children, and a partner with a return of his own, or a child on SSI, or nobody else."""
    kids = r.choice([1, 1, 2, 3]); third = r.choice(["partner", "partner", "child on SSI", "nobody"]); month_limit = (6000, 25) if r.random() < .3 else (15000, 500)
    limit = month_limit[0] + month_limit[1] * (kids - 1)
    own = round(max(limit + r.choice([-.01, 0, .01, r.uniform(-1, 1), r.uniform(-3000, 1500), r.uniform(-3000, 1500), r.uniform(-9000, 0)]), 0), 2)
    other = 0 if third == "nobody" else round(r.uniform(100, 2000), 2) if third == "child on SSI" else round(r.choice([r.uniform(100, 9000), r.uniform(5000, 60000), r.uniform(50000, 400000)]), 2)
    def split(x):
        n = r.choice([1, 2, 3]); cut = sorted(r.randint(0, round(x * 100)) for _ in range(n - 1)); c = [b - a for a, b in zip([0, *cut], [*cut, round(x * 100)])]
        return {k: v / 100 for k, v in zip(("bank_account_assets", "stock_assets", "bond_assets"), c)}
    if sort == "parts of a cent": own, other = own + r.uniform(-.004, .004) if own else 0, other + r.uniform(-.004, .004)
    people = [dict(age=30, **split(own))] + ([dict(age=33, **split(other))] if third == "partner" else [])
    if sort == "parts of a cent":
        for p in people: 
            for k in ("bank_account_assets", "stock_assets", "bond_assets"):
                if p.get(k): p[k] = p[k] + r.uniform(-.004, .004)
    n = len(people); people += [dict(age=8 - j, ids=(1, 99)) for j in range(kids)]
    if third == "child on SSI": people.append(dict(age=9, ids=(1, 99), receives_ssi=True, bank_account_assets=other))
    extra, total, unit = 0, None, {}
    if sort == "entered": total = round(own + other, 2)
    if sort == "entered with more": extra = r.choice([.01, .02, .05, 1, round(r.uniform(1, 3000), 2)]); total = round(own + other + extra, 2)
    if sort == "entered in whole dollars": total = float(math.floor(own + other)); 
    if total is not None: unit["spm_unit_cash_assets"] = total
    rows = [i for i in range(len(people)) if not (third == "partner" and i == 1)]
    return dict(kind="assets, " + sort, third=third, hers=kids, own=own, other=other, extra=extra, total=total, people=people, returns=[rows] + ([[1]] if third == "partner" else []), couples=[], unit=unit)


def asset_law(h, month, own=None):
    first, more = (15000, 500) if month >= "2026-04" else (6000, 25)
    return NEED[1][h["hers"]] if round((h["own"] if own is None else own) + h["extra"], 2) <= first + more * (h["hers"] - 1) else 0


def hand():
    ssi = lambda mother, child, total=None: dict(kind="hand", people=[dict(age=30, bank_account_assets=mother), dict(age=8, ids=(1, 99)), dict(age=9, ids=(1, 99), receives_ssi=True, bank_account_assets=child)], returns=[[0, 1, 2]], couples=[], unit={} if total is None else dict(spm_unit_cash_assets=total))
    partner = lambda mother, his, total=None: dict(kind="hand", people=[dict(age=30, bank_account_assets=mother), dict(age=33, bank_account_assets=his), dict(age=8, ids=(1, 99))], returns=[[0, 2], [1]], couples=[], unit={} if total is None else dict(spm_unit_cash_assets=total))
    a = {"ssi: 14,000.40 and 1,900.30, total 15,900": ssi(14000.40, 1900.30, 15900.), "ssi: 14,000.40 and 1,900.30, total 15,900.70": ssi(14000.40, 1900.30, 15900.70), "ssi: 5,000.40 and 1,900.30, total 6,900": ssi(5000.40, 1900.30, 6900.),
         "ssi: 15,000.00 and 1,900.30, total 16,900.29": ssi(15000., 1900.30, 16900.29), "ssi: 15,000.01 and 1,900.30, total 16,900.31": ssi(15000.01, 1900.30, 16900.31), "ssi: 9,000 and 1,900, total 10,900": ssi(9000., 1900., 10900.)}
    b = {"ssi, nothing for the unit: 14,000.40 and 1,900.30": ssi(14000.40, 1900.30), "ssi, nothing for the unit: 5,000.40 and 1,900.30": ssi(5000.40, 1900.30), "partner, nothing for the unit: 9,000 and 20,000": partner(9000., 20000.), "partner, nothing for the unit: 15,000.01 and 300,000": partner(15000.01, 300000.)}
    c = {**{k + " (beside a home with a total)": v for k, v in b.items()}, "the home with a total: 9,000 and 20,000, 29,000": partner(9000., 20000., 29000.)}
    return {"hand, entered": a, "hand, nothing entered": b, "hand, beside a home with a total": c}


REPAIR = [
    ("""        else:
            storage_error = MAX_STORAGE_STEPS * np.spacing(np.abs(total))
""", """        else:
            # The model adds the total up from the members, so nothing is for the unit alone.
            unit_only = np.zeros_like(unit_only)
            storage_error = 0
"""),
    ("""        cash_assets = where(
            unit_only < 0,
            to_the_cent(total),
""", """        contradicts = unit_only < 0
        ssi = person("nd_tanf_receives_ssi", period)
        cash_assets = where(
            contradicts,
            to_the_cent(total) - spm_unit.sum(where(ssi, own_assets, 0)),
"""),
    ("""spm_unit.sum(outside), 1""", """where(contradicts, spm_unit.sum(ssi), spm_unit.sum(outside)), 1"""),
]
CHILD = r'''
import json, re, sys
repo, homes_file, out = sys.argv[1:4]
import numpy as np, policyengine_us
from policyengine_us import Simulation
assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
sets, result = json.load(open(homes_file)), {}
MONTHLY = ("nd_tanf_work_child_care_expenses", "nd_ccap")
for name, (homes, months, years) in sets.items():
    result[name] = []
    for start in range(0, len(homes), 400):
        s = {p: {} for p in ("people", "tax_units", "marital_units", "spm_units", "families", "households")}; next_id = 1
        put = lambda k, v: {m: v for m in months} if k in MONTHLY else {y: v for y in years}
        for h, home in enumerate(homes[start:start + 400]):
            names = [f"h{h}p{i}" for i in range(len(home["people"]))]; first = next_id; next_id += len(names) + 1
            away = next_id - 1
            for i, (n, p) in enumerate(zip(names, home["people"])):
                row = {k: put(k, v) for k, v in p.items() if k != "ids"}; row["person_id"] = {y: first + i for y in years}
                if "age" in p: row["age"] = {y: p["age"] for y in ("2026", "2027")}
                if "ids" in p:
                    for k, x in zip(("parent_1_id", "parent_2_id"), p["ids"]): row[k] = {y: away if x == 99 else first + x - 1 for y in ("2026", "2027")}
                row["person_id"] = {y: first + i for y in ("2026", "2027")}
                if "receives_ssi" in p: row["receives_ssi"] = {m: True for m in months}
                s["people"][n] = row
            for u, rows in enumerate(home["returns"]): s["tax_units"][f"h{h}t{u}"] = {"members": [names[i] for i in rows]}
            single = [[i] for i in range(len(names)) if not any(i in c for c in home["couples"])]
            for u, rows in enumerate(home["couples"] + single): s["marital_units"][f"h{h}m{u}"] = {"members": [names[i] for i in rows]}
            s["spm_units"][f"h{h}s"] = {"members": names, **{k: put(k, v) for k, v in home["unit"].items()}}
            s["families"][f"h{h}f"] = {"members": names}; s["households"][f"h{h}h"] = {"members": names, "state_code": {y: "ND" for y in ("2026", "2027")}}
        sim = Simulation(situation=s); pop = sim.populations["spm_unit"]
        order = np.argsort([int(re.match(r"h(\d+)", str(i))[1]) for i in pop.ids])
        grid = np.stack([np.asarray(sim.calculate("nd_tanf", m), float)[order] for m in months], 1)
        # What the mother (first person) and the unit have, as stored for the year of each month.
        kinds = ("bank_account_assets", "stock_assets", "bond_assets"); who = np.array([int(re.match(r"h(\d+)p(\d+)", str(i))[2]) for i in sim.populations["person"].ids]); house = np.array([int(re.match(r"h(\d+)p", str(i))[1]) for i in sim.populations["person"].ids])
        have = []
        for m in months:
            a = sum(np.asarray(sim.calculate(k, m[:4]), np.float64) for k in kinds); mine = np.zeros(len(order)); mine[house[who == 0]] = a[who == 0]; have.append(mine)
        result[name] += [dict(tanf=[round(x, 2) for x in g], own=[float(x[i]) for x in have]) for i, g in enumerate(grid.tolist())]
    print(name, len(homes), flush=True)
json.dump(result, open(out, "w"))
'''


if __name__ == "__main__":
    r = random.Random(13195); size = int(os.environ.get("SIZE", "2500")); word = lambda n: (D / n).read_text().split()[0]
    sets = {"care": ([care_home(r, i) for i in range(size)], M26, ["2026", "2027"])}
    A = ["2026-03", "2026-04"]
    for sort in ("nothing entered", "entered", "entered with more", "entered in whole dollars", "parts of a cent"): sets[f"assets, {sort}"] = ([asset_home(r, i, sort) for i in range(size * 3 // 5)], A, ["2026"])
    sets["assets, the next year"] = ([asset_home(r, i, "the next year") for i in range(size * 3 // 5)], ["2027-04"], ["2026"])
    for name, homes in hand().items(): sets[name] = (list(homes.values()), ["2026-03", "2026-04", "2027-04"], ["2026"])
    OUT = pathlib.Path(tempfile.mkdtemp()); (OUT / "homes.json").write_text(json.dumps(sets)); (OUT / "child.py").write_text(CHILD)
    got, trees = {}, {}
    for name, sha in {"main": word("base"), "before": word("before"), "now": word("base"), "repair": word("base")}.items():
        trees[name] = where = f"/w/mine-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True)
        for tried in range(3):
            if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
            time.sleep(20)
        subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
    for name in ("now", "repair"): subprocess.run(["git", "-C", trees[name], "apply", "--index", str(D / "change.patch")], check=True)
    path = pathlib.Path(trees["repair"]) / "policyengine_us/variables/gov/states/nd/dhs/tanf/eligibility/nd_tanf_resources_eligible.py"; text = path.read_text()
    for a, b in REPAIR:
        assert text.count(a) == 1, a
        text = text.replace(a, b)
    path.write_text(text)
    print("tree of the new commit", subprocess.run(["git", "-C", trees["now"], "write-tree"], check=True, capture_output=True, text=True).stdout.strip(), "wanted", word("tree.txt"))
    for name, tree in trees.items():  # one after the other
        code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{tree!r}]; sys.argv=['child',{tree!r},{str(OUT / 'homes.json')!r},{str(OUT / (name + '.json'))!r}]; runpy.run_path({str(OUT / 'child.py')!r}, run_name='__main__')"
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True); print(name, "code", done.returncode, (done.stderr[-2500:] if done.returncode else ""), flush=True)
        if done.returncode: sys.exit(1)
        got[name] = json.load(open(OUT / f"{name}.json"))
    print("== hand homes: main / before / now / repair, March 2026, April 2026, April 2027")
    for name, homes in hand().items():
        for i, k in enumerate(homes): print("  ", k, "|", *(got[v][name][i]["tanf"] for v in ("main", "before", "now", "repair")))
    t = collections.defaultdict(collections.Counter); losers = []; lost = collections.Counter(); regress = []; fixed = collections.defaultdict(collections.Counter); later = []
    def tally(key, month, i, h, a, b, c, law):
        x, y, z = abs(a - law), abs(c - law), abs(b - law)
        for k in (key, key[:1] + ("all",)):
            m = t[k]; m["homes"] += 1; m["right in both" if x < .5 and y < .5 else "only now" if y < .5 else "only on main" if x < .5 else "in neither"] += 1
            m["nearer"] += y < x - .5; m["further"] += y > x + .5; m["now further than before"] += y > z + .5; m["now nearer than before"] += y < z - .5; m["moved from main"] += abs(a - c) > .5
        if y > x + .5: losers.append((key, month, i, {k: v for k, v in h.items() if k not in ("people", "returns", "couples", "kind")}, "main", a, "before", b, "now", c, "law", law))
        elif y > z + .5 and len(regress) < 5: regress.append((key, month, i, {k: v for k, v in h.items() if k not in ("people", "returns", "couples", "kind")}, "main", a, "before", b, "now", c, "law", law))
    for name, (homes, months, years) in sets.items():
        if name.startswith("hand"): continue
        for i, h in enumerate(homes):
            for j, month in enumerate(months):
                a, b, c, d = (got[v][name][i]["tanf"][j] for v in ("main", "before", "now", "repair"))
                if name == "care":
                    if month < "2026-04": t["care", "March: now = main"][bool(abs(a - c) < .5)] += 1; continue
                    for payer in ([h["who"]] if h["who"] != "both" else ["he", "she"]):
                        tally((name, h["who"] + " earns, " + payer + " pays" + (", CCAP too" if h["ccap"] else "")), month, i, h, a, b, c, care_law(h, month, payer))
                else:
                    own = got["now"][name][i]["own"][j]; law = asset_law(h, "2026-04" if month > "2026-04" else month, own if name in ("assets, the next year", "assets, parts of a cent") else None)
                    first, more = (6000, 25) if month < "2026-04" else (15000, 500); near = abs(own + h["extra"] - first - more * (h["hers"] - 1)); stored = h["other"] + own > 131072
                    if stored and near < .1: lost[name, "own assets within ten cents of the limit beside more than $131,072: right" if abs(c - law) < .5 else "the same: wrong (32-bit cents)"] += 1; continue
                    if name in ("assets, the next year", "assets, parts of a cent") and near < .02: continue
                    tally((name, h["third"] + ", " + month), month, i, h, a, b, c, law)
                    f = fixed[name, h["third"] + ", " + month]; f["homes"] += 1; f["right"] += abs(d - law) < .5; f["further than main"] += abs(d - law) > abs(a - law) + .5; f["main right, now wrong"] += abs(a - law) < .5 < abs(d - law)
                    if name == "assets, the next year" and abs(c - law) > .5 and abs(b - law) < .5: later.append((h["third"], [{k: v for k, v in p.items() if k.endswith("assets")} for p in h["people"]], "in 2027", own, "main", a, "before", b, "now", c, "repair", d, "law", law))
    print("== counts (a home counts once for each month and each possible payer)")
    for k, v in sorted(t.items(), key=str): print("  ", " | ".join(k), dict(v))
    print("== listed apart", {" | ".join(k): v for k, v in lost.items()})
    print("== with the repair"); [print("  ", " | ".join(k), dict(v)) for k, v in sorted(fixed.items())]
    print("== nothing entered for the unit, the year after the entries: right before, wrong now", len(later)); [print("  ", x) for x in later[:40]]
    print("== further from the law than on main:", len(losers), "care:", sum(x[0][0] == "care" for x in losers))
    for x in losers[:10]: print("  ", x)
    print("== further than the commit before, not further than main (at most 60)")
    for x in regress: print("  ", x)
    # The test files of the new commit on the formulas of the commit before.
    T = "policyengine_us/tests/policy/baseline/gov/states/nd/dhs/tanf"; files = []
    for f in ("nd_tanf_stepparent_income", "nd_tanf_resources_eligible_april_2026"):
        shutil.copy(f"{trees['now']}/{T}/{f}.yaml", f"{trees['before']}/{T}/{f}.yaml"); files.append(f"{T}/{f}.yaml")
    code = f"import sys,os; sys.path[:0]=[{CORE!r},{trees['before']!r}]; os.chdir({trees['before']!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({trees['before']!r}, p) for p in {files!r}], {{'verbose': False}}))"
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    print("== the new commit's two test files on the formulas before, code", done.returncode)
    for line in (done.stdout + done.stderr).splitlines():
        if any(w in line for w in ("FAILED", "passed", "failed", "AssertionError", "differs", "ERROR", "rror:")): print("  ", line[:300])
    repaired = subprocess.run([sys.executable, "-I", "-B", "-c", code.replace(trees["before"], trees["repair"]).replace(repr(files), repr([T]))], capture_output=True, text=True)
    print("== the TANF folder with the repair, code", repaired.returncode, (repaired.stdout + repaired.stderr)[-600:])
