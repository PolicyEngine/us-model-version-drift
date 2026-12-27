"""On a GitHub runner, one calculation at a time: made-up North Dakota homes on main, the commit before, the new commit, and two other formulas for the asset test.
The lawful amount is worked out here from the manual (400-19-55-05-05, 400-19-45-05, 400-19-110-05). Prints counts, hand homes and at most 200 losers."""
import collections, json, math, os, pathlib, random, shutil, subprocess, sys, tempfile, time
CORE = next((p for p in sys.path if "/runtime/core-" in p), "")
D = pathlib.Path(os.environ["PROBEDIR"])
NEED = [523, 739, 962, 1175, 1393]
KINDS = ("bank_account_assets", "stock_assets", "bond_assets")


def limit(size, month):
    one, two, more = (9000, 15000, 500) if month >= "2026-04" else (3000, 6000, 25)
    return one if size <= 1 else two + more * (size - 2)


def home(mother, kids=1, partner=None, grown=None, step=None, common=None, ssi_child=None, on_ssi=(), wages=0, grown_wages=0, total=None, land=0, land_of="mother", hide=False):
    """Amounts of assets, None if the person isn't there. on_ssi: names among partner, grown, common. hide: nobody's own assets are entered, only the total."""
    people = []; returns = [[]]; couples = []; own = left = ssi = 0
    def add(name, age, amount, ret, ids=None, wage=0, ssi_paid=0):
        nonlocal own, left, ssi
        row = dict(age=age, name=name)
        if amount and not hide: row["bank_account_assets"] = amount
        if ids: row["ids"] = ids
        if wage: row["employment_income"] = wage * 12
        if ssi_paid: row["ssi"] = 6000
        people.append(row); i = len(people) - 1
        if ret is None: returns.append([i])
        else: returns[ret].append(i)
        if ssi_paid: ssi += amount or 0
        elif name in ("mother", "stepfather"): own += amount or 0
        else: left += amount or 0
        return i
    add("mother", 45 if grown is not None else 35, mother, 0)
    if step is not None: add("stepfather", 36, step, 0); couples.append([0, 1])
    if partner is not None: add("partner", 36, partner, None, wage=wages, ssi_paid="partner" in on_ssi)
    if grown is not None: add("grown child", 23, grown, None, ids=(1, 99), wage=grown_wages, ssi_paid="grown" in on_ssi)
    for j in range(kids): add("child", 12 - j, 0, 0, ids=(1, 99))
    if common is not None: add("common child", 4, common, 0, ids=(1, 2), ssi_paid="common" in on_ssi)
    if ssi_child is not None: add("child on SSI", 9, ssi_child, 0, ids=(1, 99), ssi_paid=1)
    n_ssi = len(on_ssi) + (ssi_child is not None)
    return dict(kids=kids, own=round(own, 2), left=round(left, 2), ssi=round(ssi, 2), total=total, land=land, land_of=land_of, size=1 + kids + (step is not None), mainsize=len(people) - n_ssi, people=people, returns=returns, couples=couples, wages=wages + grown_wages, hide=hide, hides=n_ssi)


def law(h, month, reading="members"):
    s = round(h["own"] + h["left"] + h["ssi"], 2); mine = h["own"]; t = h["total"]
    if t is not None and not h["hide"] and abs(t - s) > .005:
        if t > s: mine += t - s
        elif reading == "total": mine = max(t - h["left"] - h["ssi"], 0)
    if h["land_of"] == "mother": mine += h["land"]
    return NEED[h["kids"]] if round(mine, 2) <= limit(h["size"], month) else 0


def draw(r, entry, month):
    sort = r.choice(["partner", "partner", "partner", "grown", "partner+grown", "step+common", "step+common+grown"])
    kids = r.choice([1, 1, 2, 3]); k = dict(kids=kids); on = []
    child_on_ssi = r.random() < .4
    if child_on_ssi and "step" not in sort and r.random() < .5: k["kids"] = kids = 0
    size = 1 + kids + ("step" in sort); others = ("partner" in sort) + ("grown" in sort) + ("common" in sort); L = limit(size, month); B = limit(size + others, month)
    money = lambda: round(r.choice([r.uniform(1, 500), r.uniform(1, 3000), r.uniform(100, 9000), r.uniform(5000, 40000), 0]), 2)
    own = round(max(1, r.choice([r.uniform(1, L), r.uniform(1, L), r.uniform(L, max(B, L + 500)), L + r.uniform(-30, 30), r.uniform(1, 1.5 * L), r.uniform(1, 40000)])), 2)
    if "partner" in sort: k["partner"] = money(); k["wages"] = r.choice([0, round(r.uniform(200, 5000))])
    if "grown" in sort: k["grown"] = money(); k["grown_wages"] = r.choice([0, round(r.uniform(200, 4000))])
    if "step" in sort: k["step"] = round(r.uniform(0, own / 2), 2); own = round(own - k["step"], 2); k["common"] = round(r.choice([0, r.uniform(1, 1500)]), 2)
    if child_on_ssi: k["ssi_child"] = round(r.choice([0, r.uniform(1, 2000)]), 2)
    for w in ("grown", "common"):
        if w in sort and r.random() < .15: on.append(w); k["grown_wages" if w == "grown" else "x"] = 0
    k.pop("x", 0); k["on_ssi"] = tuple(on)
    h = home(own, **k); s = round(h["own"] + h["left"] + h["ssi"], 2); t = None
    if entry == "to the cent": t = s
    elif entry == "a cent below": t = round(s - .01, 2)
    elif entry == "whole dollars down": t = float(math.floor(s))
    elif entry == "nearest dollar": t = float(round(s))
    elif entry == "nearest hundred": t = float(round(s / 100) * 100)
    elif entry == "far below": t = round(r.choice([s * r.uniform(.2, .98), r.uniform(0, s)]), 2)
    elif entry == "zero": t = 0.
    elif entry == "at a limit, below": t = round(min(s - .01, h["ssi"] + r.choice([L, B]) + r.choice([-.01, 0, .01, r.uniform(-1, 1)])), 2)
    if entry in ("only the total", "land", "land, whole dollars down"):
        if entry == "only the total": h = home(own, **k, hide=True, total=s)
        else: h = home(own, **k, land=round(r.uniform(500, 9000)), land_of=r.choice(["mother", "somebody left out"]), total=float(math.floor(s)) if "whole" in entry else None)
    else: h["total"] = t
    h["sort"] = sort + (" + child on SSI" if child_on_ssi else "") + (", no other child" if not kids else "") + (" (" + ",".join(on) + " on SSI)" if on else "")
    return h


def hand():
    return {
        "1 mother 9,000.40, partner 6,490.30, child; 15,490": home(9000.40, partner=6490.30, total=15490.),
        "2 mother 5,000.40, partner 7,000.50, only child on SSI 500.30; 12,501": home(5000.40, 0, partner=7000.50, ssi_child=500.30, total=12501.),
        "3 mother 12,000.40, partner 2,000.40 earns 3,000, only child on SSI; 14,000": home(12000.40, 0, partner=2000.40, wages=3000, ssi_child=0, total=14000.),
        "4 the same, 14,000.80 entered": home(12000.40, 0, partner=2000.40, wages=3000, ssi_child=0, total=14000.80),
        "5 the same as 3, nothing entered": home(12000.40, 0, partner=2000.40, wages=3000, ssi_child=0),
        "6 the same as 3, partner without wages": home(12000.40, 0, partner=2000.40, ssi_child=0, total=14000.),
        "7 the same as 3, mother 8,000.40, partner 6,000.40": home(8000.40, 0, partner=6000.40, wages=3000, ssi_child=0, total=14000.),
        "8 mother 15,200.40, partner 100.20 earns 3,000, child; 15,300": home(15200.40, partner=100.20, wages=3000, total=15300.),
        "9 mother 15,000.00, partner 499.99 earns 3,000, child; 15,499.98": home(15000., partner=499.99, wages=3000, total=15499.98),
        "10 mother 15,000.01, partner 499.99 earns 3,000, child; 15,499.99": home(15000.01, partner=499.99, wages=3000, total=15499.99),
        "11 mother 15,000.02, partner 499.98 earns 3,000, child; 15,499.99": home(15000.02, partner=499.98, wages=3000, total=15499.99),
        "12 mother 15,000.02, partner 499.98 without wages, child; 15,499.99": home(15000.02, partner=499.98, total=15499.99),
        "13 mother 15,000.02, partner 500.01, child; 15,500.01": home(15000.02, partner=500.01, total=15500.01),
        "14 mother 15,100.40, grown daughter 200.30 earns 2,000, child; 15,300": home(15100.40, grown=200.30, grown_wages=2000, total=15300.),
        "15 mother 5,000.40, partner 1,015.30, child; 6,015": home(5000.40, partner=1015.30, total=6015.),
        "16 mother 4,000.40, partner 1,000.40 earns 3,000, only child on SSI; 5,000": home(4000.40, 0, partner=1000.40, wages=3000, ssi_child=0, total=5000.),
        "17 mother 9,000.40, stepfather 6,000, common child 400.30, grown daughter 500.30, child; 15,900": home(9000.40, step=6000., common=400.30, grown=500.30, total=15900.),
        "18 mother 9,000.40, partner 5,000.30, grown daughter 1,900.30, child; 15,900": home(9000.40, partner=5000.30, grown=1900.30, total=15900.),
        "19 mother 9,000.40, partner 6,000.30, grown daughter on SSI 1,900.30, child; 16,900": home(9000.40, partner=6000.30, grown=1900.30, on_ssi=("grown",), total=16900.),
        "20 mother 9,000.40, partner 6,490.30, child; total of 0": home(9000.40, partner=6490.30, total=0.),
        "21 mother 16,000, partner 100, child; total of 0": home(16000., partner=100., total=0.),
        "22 mother 9,000.40, partner 1,000.30, child, her land 5,400; 10,000": home(9000.40, partner=1000.30, total=10000., land=5400),
        "23 mother 10,000, child; 10,000 (must not move)": home(10000., total=10000.),
        "24 only a total of 15,400: mother 9,000, partner 6,400, child": home(9000., partner=6400., hide=True, total=15400.),
        "25 only a total of 12,000: mother 6,000, partner 6,000, only child on SSI": home(6000., 0, partner=6000., ssi_child=0, hide=True, total=12000.),
        "26 mother 9,000, partner 0 has land 6,400, child, nothing entered": home(9000., partner=0, land=6400, land_of="partner"),
    }


CHILD = r'''
import json, re, sys
repo, homes_file, out = sys.argv[1:4]
import numpy as np, policyengine_us
from policyengine_us import Simulation
assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
sets, result = json.load(open(homes_file)), {}
for name, (homes, month) in sets.items():
    result[name] = []; Y = month[:4]
    for start in range(0, len(homes), 400):
        s = {p: {} for p in ("people", "tax_units", "marital_units", "spm_units", "families", "households")}; n = 1
        for h, home in enumerate(homes[start:start + 400]):
            names = [f"h{h}p{i}" for i in range(len(home["people"]))]; first = n; away = n + len(names); n = away + 1
            for i, (who, p) in enumerate(zip(names, home["people"])):
                row = {k: {Y: v} for k, v in p.items() if k in ("bank_account_assets", "employment_income", "ssi", "age")}; row["person_id"] = {Y: first + i}
                if "ids" in p:
                    for k, x in zip(("parent_1_id", "parent_2_id"), p["ids"]): row[k] = {Y: away if x == 99 else first + x - 1}
                s["people"][who] = row
            for u, rows in enumerate(home["returns"]): s["tax_units"][f"h{h}t{u}"] = {"members": [names[i] for i in rows]}
            for u, rows in enumerate(home["couples"] + [[i] for i in range(len(names)) if not any(i in c for c in home["couples"])]): s["marital_units"][f"h{h}m{u}"] = {"members": [names[i] for i in rows]}
            s["spm_units"][f"h{h}s"] = {"members": names, **({} if home["total"] is None else {"spm_unit_cash_assets": {Y: home["total"]}})}
            s["families"][f"h{h}f"] = {"members": names}; s["households"][f"h{h}h"] = {"members": names, "state_code": {Y: "ND"}, **({"household_other_real_estate_equity": {Y: home["land"]}} if home["land"] else {})}
        sim = Simulation(situation=s); order = np.argsort([int(re.match(r"h(\d+)", str(i))[1]) for i in sim.populations["spm_unit"].ids])
        g = np.asarray(sim.calculate("nd_tanf", month), float)[order]; k = np.asarray(sim.calculate("nd_tanf_resources_eligible", month), bool)[order]
        result[name] += [[round(float(a), 2), bool(b)] for a, b in zip(g, k)]
    print(name, len(homes), flush=True)
json.dump(result, open(out, "w"))
'''
ENTRIES = ["to the cent", "a cent below", "whole dollars down", "nearest dollar", "nearest hundred", "at a limit, below", "far below", "zero", "nothing", "only the total", "land", "land, whole dollars down"]
V = ("main", "before", "now", "edit", "either")


def build():
    r = random.Random(858); size = int(os.environ.get("SIZE", "800")); sets = {}
    for e in ENTRIES:
        for m in ("2026-03", "2026-04"): sets[f"{e} | {m}"] = ([draw(r, e, m) for _ in range(size if m == "2026-04" else size // 2)], m)
    for k, h in hand().items():
        for m in ("2026-03", "2026-04"): sets[f"hand {m} | {k}"] = ([h], m)
    return sets


if __name__ == "__main__":
    word = lambda n: (D / n).read_text().split()[0]; sets = build()
    OUT = pathlib.Path(tempfile.mkdtemp()); (OUT / "homes.json").write_text(json.dumps(sets)); (OUT / "child.py").write_text(CHILD); trees = {}
    F = "policyengine_us/variables/gov/states/nd/dhs/tanf/eligibility/nd_tanf_resources_eligible.py"
    for name in V:
        trees[name] = where = f"/w/check-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True)
        for tried in range(3):
            if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
            time.sleep(20)
        subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
        if name != "main": subprocess.run([*git, "apply", "--index", "--whitespace=nowarn", str(D / ("before.patch" if name == "before" else "change.patch"))], check=True)
        if name in ("edit", "either"): shutil.copy(D / f"{name}_formula.txt", f"{where}/{F}")
    print("tree of the new commit", subprocess.run(["git", "-C", trees["now"], "write-tree"], check=True, capture_output=True, text=True).stdout.strip(), "wanted", word("tree.txt"))
    got = {}
    for name, tree in trees.items():
        code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{tree!r}]; sys.argv=['child',{tree!r},{str(OUT / 'homes.json')!r},{str(OUT / (name + '.json'))!r}]; runpy.run_path({str(OUT / 'child.py')!r}, run_name='__main__')"
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True); print(name, "code", done.returncode, (done.stderr[-2500:] if done.returncode else ""), flush=True)
        if done.returncode: sys.exit(1)
        got[name] = json.load(open(OUT / f"{name}.json"))
    print("== hand homes: main, before, now, edit, either | law by the members' entries, law by the total")
    for name, (homes, m) in sets.items():
        if name.startswith("hand"): print("  ", name[5:], "|", *(got[v][name][0][0] for v in V), "|", law(homes[0], m), law(homes[0], m, "total"))
    t = collections.defaultdict(collections.Counter); losers = collections.defaultdict(list); most = collections.Counter(); kinds = collections.Counter()
    for name, (homes, m) in sets.items():
        if name.startswith("hand"): continue
        e = name.split(" | ")[0]
        for i, h in enumerate(homes):
            g = {v: got[v][name][i][0] for v in V}; x, y = law(h, m), law(h, m, "total"); off = lambda v, z: abs(g[v] - z)
            for key in (e, "wages" if h["wages"] else "no wages"):
                q = t[key]; q["homes"] += 1; a, b = off("main", x) < .5, off("now", x) < .5
                q["right in both" if a and b else "only now" if b else "only on main" if a else "in neither"] += 1
                for v in V[1:]:
                    q["further " + v] += off(v, x) > off("main", x) + .5; q["right " + v] += off(v, x) < .5
                    q["further by both readings " + v] += off(v, x) > off("main", x) + .5 and off(v, y) > off("main", y) + .5
                    q["further by the total's " + v] += off(v, y) > off("main", y) + .5
            for v in ("before", "now", "edit", "either"):
                if off(v, x) > off("main", x) + .5: most[e, v] = max(most[e, v], round(12 * (off(v, x) - off("main", x)))); kinds[e, v, "main pays" if g["main"] else "main pays 0", "law pays" if x else "law 0"] += 1
            if off("now", x) > off("main", x) + .5: losers[e].append((h["sort"], m, "children", h["kids"], "own", h["own"], "left out", h["left"], "wages", h["wages"], "SSI", h["ssi"], "total", h["total"], "land", h["land"], h["land_of"] if h["land"] else "", "|", *(g[v] for v in V), "| law", x, y))
            # the group in which the last commit gives a grant that main and the commit before don't
            if g["now"] and not g["before"]: kinds["the last commit's new grants: " + ("below the sum" if h["total"] is not None else e), "main pays" if g["main"] else "main pays 0", "law pays by both" if x and y else "law 0 by both" if not x and not y else "law pays by the members' entries only" if x else "law pays by the total only"] += 1
    print("== counts")
    for k, v in t.items(): print("  ", k, {a: b for a, b in v.items() if b})
    print("== largest a year", {" | ".join(k): v for k, v in most.items()})
    print("== kinds"); [print("  ", " | ".join(k), v) for k, v in sorted(kinds.items())]
    print("== homes further on the new commit than on main (main, before, now, edit, either)")
    for k, rows in losers.items(): print("  ", k, len(rows)); [print("     ", *z) for z in rows[:14]]
    TEST = "policyengine_us/tests/policy/baseline/gov/states/nd/dhs/tanf"; new = f"{TEST}/nd_tanf_resources_eligible_april_2026.yaml"
    def tests(tree, paths, label):
        code = f"import sys,os; sys.path[:0]=[{CORE!r},{tree!r}]; os.chdir({tree!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({tree!r}, p) for p in {paths!r}], {{'verbose': False}}))"
        done = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True); print("==", label, "code", done.returncode)
        for line in (done.stdout + done.stderr).splitlines():
            if any(w in line for w in ("FAILED", " passed", " failed", "AssertionError", "differs", "rror:")): print("  ", line[:300])
        if done.returncode not in (0, 1): print((done.stdout + done.stderr)[-1200:])
    shutil.copy(f"{trees['now']}/{new}", f"{trees['before']}/{new}"); tests(trees["before"], [new], "the new commit's asset test file on the formula before")
    tests(trees["edit"], [TEST], "the TANF folder with the edit"); tests(trees["either"], [TEST], "the TANF folder with the other formula")
