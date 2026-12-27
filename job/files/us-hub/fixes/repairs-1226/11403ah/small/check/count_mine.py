"""On a GitHub runner, one calculation at a time: made-up North Dakota homes on main, the commit before, the new commit and the new commit with one more edit.
The lawful amount is worked out here from the manual (400-19-55-05-05, 400-19-110-05). Prints counts, hand homes and at most 200 homes further from the law than on main."""
import collections, json, math, os, pathlib, random, shutil, struct, subprocess, sys, tempfile, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
D = pathlib.Path(os.environ["PROBEDIR"])
NEED = [523, 739, 962, 1175, 1393]  # one caretaker and 0, 1, 2 ... children, from October 2025
f32 = lambda x: struct.unpack("f", struct.pack("f", x))[0]
def step(x, up):
    n = struct.unpack("i", struct.pack("f", x))[0]; return struct.unpack("f", struct.pack("i", n + (1 if up else -1)))[0]
def limit(size, month):
    one, two, more = (9000, 15000, 500) if month >= "2026-04" else (3000, 6000, 25)
    return one if size <= 1 else two + more * (size - 2)
KINDS = ("bank_account_assets", "stock_assets", "bond_assets")


def make(sort, mothers, others, kids, total=None, second=0, parts=None):
    """sort: nobody, ssi, partner, partner+ssi, common child, grown. `mothers` and `others` are lists of (amount by kind). Rows: 0 mother, 1 the other adult if any."""
    row = lambda age, a=None, **k: dict(age=age, **{n: v for n, v in zip(KINDS, a or []) if v}, **k)
    people = [row(35, mothers)]; couples = []; returns = [[0]]; ssi_amount = other_amount = 0
    adult = sort in ("partner", "partner+ssi", "common child", "grown")
    if sort in ("partner", "partner+ssi"): people.append(row(36, others["adult"])); returns.append([1]); other_amount += sum(others["adult"])
    if sort == "grown": people.append(row(18 + 5, others["adult"], ids=(1, 99))); people[0]["age"] = 45; returns.append([1]); other_amount += sum(others["adult"])
    if sort == "common child": people.append(row(36, [second])); couples = [[0, 1]]; returns = [[0, 1]]
    for j in range(kids): people.append(row(12 - j, None, ids=(1, 99))); returns[0].append(len(people) - 1)
    if sort == "common child": people.append(row(4, others["child"], ids=(1, 2))); returns[0].append(len(people) - 1); other_amount += sum(others["child"])
    if sort in ("ssi", "partner+ssi"): people.append(row(9, others["child"], ids=(1, 99), ssi=6000)); returns[0].append(len(people) - 1); ssi_amount = sum(others["child"])
    size = 1 + kids + (sort == "common child"); everybody = len(people) - (sort in ("ssi", "partner+ssi"))
    return dict(sort=sort, kids=kids, own=round(sum(mothers) + second, 6), left=round(other_amount, 6), ssi=round(ssi_amount, 6), total=total, size=size, mainsize=everybody, people=people, returns=returns, couples=couples)


def split(r, x):
    n = r.choice([1, 1, 2, 3]); c = round(x * 100); cut = sorted(r.randint(0, c) for _ in range(n - 1)); return [(b - a) / 100 for a, b in zip([0, *cut], [*cut, c])]


def draw(r, entry):
    sort = r.choice(["nobody", "ssi", "ssi", "partner", "partner", "partner+ssi", "common child", "grown"]); kids = r.choice([1, 1, 2, 3])
    if sort in ("ssi", "partner+ssi") and r.random() < .35: kids = 0
    size = 1 + kids + (sort == "common child"); month = r.choice(["2026-03", "2026-04", "2026-04"]); L = limit(size, month)
    own = r.choice([L, L - .01, L + .01, L + r.uniform(-1, 1), L + r.uniform(-1500, 700), r.uniform(1, L), r.uniform(1, 1.3 * L), r.uniform(1, L), r.uniform(1, 60000)]); own = round(max(own, 1), 2)
    big = lambda: round(r.choice([r.uniform(1, 500), r.uniform(100, 9000), r.uniform(100, 9000), r.uniform(5000, 60000), math.exp(r.uniform(0, math.log(800000)))]), 2)
    child = round(r.choice([r.uniform(1, 2000), r.uniform(1, 2000), r.uniform(1, 20000)]), 2)
    second = round(r.uniform(0, own - .01), 2) if sort == "common child" else 0
    others = dict(adult=split(r, big()), child=split(r, child))
    h = make(sort, split(r, round(own - second, 2)), others, kids, None, second)
    s = round(h["own"] + h["left"] + h["ssi"], 2)
    if entry == "to the cent": t = s
    elif entry == "a cent off": t = round(s + r.choice([-.01, .01]), 2)
    elif entry == "a storage step off": t = step(f32(s), r.random() < .5)
    elif entry == "whole dollars down": t = float(math.floor(s))
    elif entry == "nearest dollar": t = float(round(s))
    elif entry == "nearest hundred": t = float(round(s / 100) * 100)
    elif entry == "far off": t = round(r.choice([s * r.uniform(.2, .98), r.uniform(1, 40000), s * r.uniform(1.02, 2)]), 2)
    elif entry == "at a limit": t = round(h["ssi"] + limit(r.choice([h["size"], h["mainsize"]]), month) + r.choice([-.01, 0, .01, r.uniform(-1, 1)]), 2)
    else: t = None
    h["total"] = t
    if entry == "parts of a cent":
        for p in h["people"]:
            for k in KINDS:
                if p.get(k): p[k] += r.uniform(-.0049, .0049)
    return h


def law(h, month, reading="members", own=None):
    """Which assets are the household's: the entries of its members, and what the unit's total has above everybody's entries."""
    s = round(h["own"] + h["left"] + h["ssi"], 2); mine = h["own"] if own is None else own; t = h["total"]
    if t is not None and abs(t - s) > .005 + (.004 if s > 65536 else 0) + (.03 if s > 262144 else .008 if s > 131072 else 0):
        if t > s: mine = mine + t - s
        elif reading == "total": mine = max(t - h["left"] - h["ssi"], 0)
    return NEED[h["kids"]] if round(mine, 2) <= limit(h["size"], month) else 0


def hand():
    o = lambda adult=0, child=0: dict(adult=[adult], child=[child])
    S = lambda own, child, total=None, kids=1: make("ssi", [own], o(0, child), kids, total)
    P = lambda own, his, total=None, kids=1: make("partner", [own], o(his), kids, total)
    entered = {"1 parent 14,000.40, SSI child 1,900.30, child; total 15,900": S(14000.40, 1900.30, 15900.), "2 the same with 15,000.00; total 16,900.30": S(15000., 1900.30, 16900.30), "3 15,000.01; total 16,900.31": S(15000.01, 1900.30, 16900.31),
        "4 14,999.99; total 16,900.29": S(14999.99, 1900.30, 16900.29), "5 15,000.00; total a cent less, 16,900.29": S(15000., 1900.30, 16900.29), "6 6,100.40 and 1,900.30; total 8,000": S(6100.40, 1900.30, 8000.), "7 6,000.00 and 1,900.30; total 7,900": S(6000., 1900.30, 7900.),
        "8 mother 9,000.40, partner 6,490.30; total 15,490": P(9000.40, 6490.30, 15490.), "9 mother 8,000.40, partner 7,000.30; total 15,000": P(8000.40, 7000.30, 15000.), "10 mother 8,000.40, partner 7,001.30; total 15,001": P(8000.40, 7001.30, 15001.),
        "11 mother 5,000.40, partner 1,015.30; total 6,015": P(5000.40, 1015.30, 6015.), "12 mother 5,000.40, partner 7,000.50, SSI child 500.30, no other child; total 12,501": make("partner+ssi", [5000.40], o(7000.50, 500.30), 0, 12501.),
        "13 mother 14,000.40, stepfather 1,400.00, common child 400.30, her child; total 15,800": make("common child", [14000.40], o(0, 400.30), 1, 15800., 1400.), "14 mother 9,000.40, grown daughter 6,490.30; total 15,490": make("grown", [9000.40], o(6490.30), 1, 15490.),
        "15 mother 10,000, child; total 10,000": make("nobody", [10000.], o(), 1, 10000.), "16 mother 15,000.40, child; total 15,000": make("nobody", [15000.40], o(), 1, 15000.)}
    none = {"a 7,000.006 + 7,999.986, partner 10,000.006": make("partner", [7000.006, 7999.986], o(10000.006), 1), "b 14,000.40, SSI child 1,900.30": S(14000.40, 1900.30), "c mother 15,000.01, partner 300,000": P(15000.01, 300000.), "d mother 15,000, partner 300,000": P(15000., 300000.), "e mother 10,000, child": make("nobody", [10000.], o(), 1), "f mother 9,000.40, partner 6,490.30": P(9000.40, 6490.30)}
    beside = {**{k + " (nothing entered)": v for k, v in none.items()}, "g the home with a total: mother 9,000, partner 20,000, 29,000": P(9000., 20000., 29000.)}
    return {"hand, entered": entered, "hand, nothing entered": none, "hand, beside a home with a total": beside}


REPAIR = [("""                cash_assets + unit_only,
            )
""", """                cash_assets + unit_only,
            )
            # It has the assets of everybody else in it, so everybody else counts for the
            # limit too.
            ssi = person("nd_tanf_receives_ssi", period)
            outside = where(spm_unit.project(unit_only < 0), ssi, outside)
""")]
CHILD = r'''
import json, re, sys
repo, homes_file, out = sys.argv[1:4]
import numpy as np, policyengine_us
from policyengine_us import Simulation
assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
sets, result = json.load(open(homes_file)), {}
Y = ("2026", "2027")
KINDS = ("bank_account_assets", "stock_assets", "bond_assets")
for name, (homes, months) in sets.items():
    result[name] = []
    for start in range(0, len(homes), 400):
        s = {p: {} for p in ("people", "tax_units", "marital_units", "spm_units", "families", "households")}; n = 1
        for h, home in enumerate(homes[start:start + 400]):
            names = [f"h{h}p{i}" for i in range(len(home["people"]))]; first = n; away = n + len(names); n = away + 1
            for i, (who, p) in enumerate(zip(names, home["people"])):
                row = {k: {"2026": v} for k, v in p.items() if k in KINDS}; row["person_id"] = {y: first + i for y in Y}; row["age"] = {y: p["age"] for y in Y}
                if "ssi" in p: row["ssi"] = {y: p["ssi"] for y in Y}
                if "ids" in p:
                    for k, x in zip(("parent_1_id", "parent_2_id"), p["ids"]): row[k] = {y: away if x == 99 else first + x - 1 for y in Y}
                s["people"][who] = row
            for u, rows in enumerate(home["returns"]): s["tax_units"][f"h{h}t{u}"] = {"members": [names[i] for i in rows]}
            for u, rows in enumerate(home["couples"] + [[i] for i in range(len(names)) if not any(i in c for c in home["couples"])]): s["marital_units"][f"h{h}m{u}"] = {"members": [names[i] for i in rows]}
            s["spm_units"][f"h{h}s"] = {"members": names, **({} if home["total"] is None else {"spm_unit_cash_assets": {"2026": home["total"]}})}
            s["families"][f"h{h}f"] = {"members": names}; s["households"][f"h{h}h"] = {"members": names, "state_code": {y: "ND" for y in Y}}
        sim = Simulation(situation=s); number = lambda ids: np.array([int(re.match(r"h(\d+)", str(i))[1]) for i in ids])
        order = np.argsort(number(sim.populations["spm_unit"].ids)); house = number(sim.populations["person"].ids); who = np.array([int(str(i).split("p")[1]) for i in sim.populations["person"].ids])
        grid = np.stack([np.asarray(sim.calculate("nd_tanf", m), float)[order] for m in months], 1); ok = np.stack([np.asarray(sim.calculate("nd_tanf_resources_eligible", m), bool)[order] for m in months], 1)
        have = []
        for m in months:
            a = sum(np.round(np.asarray(sim.calculate(k, m[:4]), np.float64), 2) for k in KINDS); mine = np.zeros(len(order))
            for i, home in enumerate(homes[start:start + 400]): mine[i] = a[(house == i) & ((who == 0) | ((who == 1) & (home["sort"] == "common child")))].sum()
            have.append(mine)
        result[name] += [dict(tanf=[round(x, 2) for x in g], ok=[bool(x) for x in k], own=[float(x[i]) for x in have]) for i, (g, k) in enumerate(zip(grid.tolist(), ok.tolist()))]
    print(name, len(homes), flush=True)
json.dump(result, open(out, "w"))
'''
ENTRIES = ["to the cent", "a cent off", "a storage step off", "whole dollars down", "nearest dollar", "nearest hundred", "far off", "at a limit"]


if __name__ == "__main__":
    r = random.Random(3195); size = int(os.environ.get("SIZE", "700")); word = lambda n: (D / n).read_text().split()[0]; A = ["2026-03", "2026-04"]; sets = {}
    for e in ENTRIES: sets["total entered, " + e] = ([draw(r, e) for _ in range(size)], A)
    sets["nothing entered"] = ([draw(r, "nothing") for _ in range(size)], A)
    sets["nothing entered, parts of a cent"] = ([draw(r, "parts of a cent") for _ in range(size)], A)
    sets["nothing entered, the next year"] = ([draw(r, "nothing") for _ in range(size)], ["2027-04"])
    mixed = [draw(r, "nothing") for _ in range(size)]
    for i in range(0, size, 400): mixed[i] = draw(r, "to the cent")
    sets["mixed run"] = (mixed, A)
    for name, homes in hand().items(): sets[name] = (list(homes.values()), ["2026-03", "2026-04", "2027-04"])
    OUT = pathlib.Path(tempfile.mkdtemp()); (OUT / "homes.json").write_text(json.dumps(sets)); (OUT / "child.py").write_text(CHILD); trees = {}
    for name in ("main", "before", "now", "repair"):
        trees[name] = where = f"/w/mine-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True)
        for tried in range(3):
            if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
            time.sleep(20)
        subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
        if name != "main": subprocess.run([*git, "apply", "--index", str(D / ("before.patch" if name == "before" else "change.patch"))], check=True)
    path = pathlib.Path(trees["repair"]) / "policyengine_us/variables/gov/states/nd/dhs/tanf/eligibility/nd_tanf_resources_eligible.py"; text = path.read_text()
    for a, b in REPAIR:
        assert text.count(a) == 1, a
        text = text.replace(a, b)
    path.write_text(text)
    print("tree of the new commit", subprocess.run(["git", "-C", trees["now"], "write-tree"], check=True, capture_output=True, text=True).stdout.strip(), "wanted", word("tree.txt"))
    got = {}
    for name, tree in trees.items():  # one after the other
        code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{tree!r}]; sys.argv=['child',{tree!r},{str(OUT / 'homes.json')!r},{str(OUT / (name + '.json'))!r}]; runpy.run_path({str(OUT / 'child.py')!r}, run_name='__main__')"
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True); print(name, "code", done.returncode, (done.stderr[-2500:] if done.returncode else ""), flush=True)
        if done.returncode: sys.exit(1)
        got[name] = json.load(open(OUT / f"{name}.json"))
    V = ("main", "before", "now", "repair")
    print("== hand homes: main / before / now / repair for March 2026, April 2026, April 2027; law for March and April 2026 (members' entries right)")
    for name, homes in hand().items():
        for i, (k, h) in enumerate(homes.items()): print("  ", k, "|", *(got[v][name][i]["tanf"] for v in V), "| law", law(h, "2026-03"), law(h, "2026-04"))
    t = collections.defaultdict(collections.Counter); losers = collections.defaultdict(list); apart = collections.Counter(); kinds = collections.Counter(); largest = collections.Counter(); nomatch = []
    for name, (homes, months) in sets.items():
        if name.startswith("hand"): continue
        for i, h in enumerate(homes):
            for j, month in enumerate(months):
                m, b, c, d = (got[v][name][i]["tanf"][j] for v in V); s = h["own"] + h["left"] + h["ssi"]; T = h["total"]
                x = law(h, month, own=got["now"][name][i]["own"][j] if "parts" in name or "next year" in name else None); y = law(h, month, "total")
                low = T is not None and T < s - .005
                mine = h["own"] + (max(T - s, 0) if T is not None else 0)
                near = abs(mine - limit(h["size"], month)) < .1
                if near and (max(s, T or 0) > 65536 or "parts" in name or "step" in name):
                    apart[name, "right" if abs(c - x) < .5 else "wrong now and on main" if abs(c - m) < .5 or (c > 0) == (m > 0) else "wrong now, main paid" if m else "wrong now, main paid nothing"] += 1; continue
                for key in ((name, h["sort"]), (name, "all")):
                    q = t[key]; q["home-months"] += 1; q["right in both" if abs(m - x) < .5 and abs(c - x) < .5 else "only now" if abs(c - x) < .5 else "only on main" if abs(m - x) < .5 else "in neither"] += 1
                    q["further"] += abs(c - x) > abs(m - x) + .5; q["nearer"] += abs(c - x) < abs(m - x) - .5; q["further, commit before"] += abs(b - x) > abs(m - x) + .5; q["further, repair"] += abs(d - x) > abs(m - x) + .5; q["repair right"] += abs(d - x) < .5
                    q["further if the total is right"] += abs(c - y) > abs(m - y) + .5; q["repair further if the total is right"] += abs(d - y) > abs(m - y) + .5
                    q["paid on main, not now"] += m > 0 and not c; q["other asset result than main"] += got["now"][name][i]["ok"][j] != got["main"][name][i]["ok"][j]; q["total below"] += low
                if abs(c - x) > abs(m - x) + .5:
                    losers[name].append((h["sort"], month, "children", h["kids"], "own", h["own"], "left out", h["left"], "SSI", h["ssi"], "total", T, "main", m, "before", b, "now", c, "repair", d, "law", x)); kinds[h["sort"], month, "main's grant right" if abs(m - x) < .5 else "main nearer"] += 1; largest[h["sort"], month] = max(largest[h["sort"], month], 12 * (abs(c - x)))
                if c and abs(c - NEED[h["kids"]]) > .5 and len(nomatch) < 8: nomatch.append((name, h["sort"], month, h["kids"], "main", m, "now", c, "table", NEED[h["kids"]]))
    print("== counts, a home counts once a month")
    for k, v in t.items(): print("  ", " | ".join(k), {a: b for a, b in v.items() if b})
    print("== listed apart: within ten cents of the limit beside amounts that lose cents in storage", {" | ".join(k): v for k, v in apart.items()})
    print("== grants now that aren't the table's", nomatch)
    print("== further from the law than on main:", sum(map(len, losers.values())), {" | ".join(k): v for k, v in kinds.items()}, "largest a year", {" | ".join(k): v for k, v in largest.items()})
    for name, rows in losers.items():
        print("  ", name, len(rows)); [print("     ", *x) for x in rows[:12]]
    TEST = "policyengine_us/tests/policy/baseline/gov/states/nd/dhs/tanf"; new = f"{TEST}/nd_tanf_resources_eligible_april_2026.yaml"
    def tests(tree, paths, label):
        code = f"import sys,os; sys.path[:0]=[{CORE!r},{tree!r}]; os.chdir({tree!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({tree!r}, p) for p in {paths!r}], {{'verbose': False}}))"
        done = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True); print("==", label, "code", done.returncode)
        for line in (done.stdout + done.stderr).splitlines():
            if any(w in line for w in ("FAILED", " passed", " failed", "AssertionError", "differs", "rror:")): print("  ", line[:300])
        if done.returncode not in (0, 1): print((done.stdout + done.stderr)[-1200:])
    tests(trees["now"], [new], "the asset test file on the new commit")
    shutil.copy(f"{trees['now']}/{new}", f"{trees['before']}/{new}"); tests(trees["before"], [new], "the new commit's asset test file on the formulas before")
    tests(trees["repair"], [TEST], "the TANF folder with the one more edit")
