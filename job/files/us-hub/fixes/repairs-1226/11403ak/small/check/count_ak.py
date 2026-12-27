"""On a GitHub runner, one calculation at a time: made-up North Dakota homes on main, the commit before and the new commit.
The lawful amount is worked out here from the manual (400-19-55-05-05, -05-10, 400-19-110-05), with each member's own entries. Prints counts, hand homes and at most 200 homes further from the law than on main."""
import collections, json, math, os, pathlib, random, shutil, struct, subprocess, sys, tempfile, time
CORE = next((p for p in sys.path if "/runtime/core-" in p), "")
D = pathlib.Path(os.environ["PROBEDIR"])
# rows: caretakers in the household; columns: children 0, 1, 2 ... (from October 2025)
NEED = {0: [0, 366, 536, 697, 866, 1028], 1: [523, 739, 962, 1175, 1393, 1612], 2: [739, 962, 1175, 1393, 1612, 1830]}
KINDS = ("bank_account_assets", "stock_assets", "bond_assets")
f32 = lambda x: struct.unpack("f", struct.pack("f", x))[0]
def step(x, up):
    n = struct.unpack("i", struct.pack("f", x))[0]; return struct.unpack("f", struct.pack("i", n + (1 if up else -1)))[0]
def limit(size, month):
    one, two, more = (9000, 15000, 500) if month >= "2026-04" else (3000, 6000, 25)
    return one if size <= 1 else two + more * (size - 2)


def make(sort, mine, out=None, kids=1, total=None, second=0, estate=None, years=None):
    """mine: the mother's accounts (for "ssi mother" the first child's). out: accounts of people who don't count: adult, child, mother. second: the second parent's or stepfather's own account."""
    out = out or {}; row = lambda age, a=None, **k: dict(age=age, **{n: v for n, v in zip(KINDS, a or []) if v}, **k)
    people = [row(35, out["mother"], ssi=6000) if sort == "ssi mother" else row(35, mine)]; couples = []; returns = [[0]]; inside = [] if sort == "ssi mother" else [0]; care = 0 if sort == "ssi mother" else 1
    left = ssi = 0
    if sort in ("partner", "partner+ssi"): people.append(row(36, out["adult"])); returns.append([1]); left += sum(out["adult"])
    if sort == "grown": people.append(row(23, out["adult"], ids=(1, 99))); people[0]["age"] = 45; returns.append([1]); left += sum(out["adult"])
    if sort == "common child": people.append(row(36, [second])); couples = [[0, 1]]; returns = [[0, 1]]; inside.append(1)
    if sort == "both parents": people.append(row(36, [second], is_disabled=True)); couples = [[0, 1]]; returns = [[0, 1]]; inside.append(1); care = 2
    for j in range(kids):
        people.append(row(12 - j, mine if sort == "ssi mother" and j == 0 else None, ids=(1, 2) if sort == "both parents" else (1, 99))); returns[0].append(len(people) - 1); inside.append(len(people) - 1)
    if sort == "common child": people.append(row(4, out["child"], ids=(1, 2))); returns[0].append(len(people) - 1); left += sum(out["child"])
    if sort in ("ssi", "partner+ssi"): people.append(row(9, out["child"], ids=(1, 99), ssi=6000)); returns[0].append(len(people) - 1); ssi = sum(out["child"])
    if sort == "ssi mother": ssi = sum(out["mother"])
    size = len(inside); everybody = len(people) - (sort in ("ssi", "partner+ssi", "ssi mother"))
    return dict(sort=sort, kids=kids, care=care, own=round(sum(mine) + second, 6), left=round(left, 6), ssi=round(ssi, 6), total=total, estate=estate, years=years, size=size, mainsize=everybody, people=people, returns=returns, couples=couples, inside=inside)


def split(r, x):
    n = r.choice([1, 1, 2, 3]); c = round(x * 100); cut = sorted(r.randint(0, c) for _ in range(n - 1)); return [(b - a) / 100 for a, b in zip([0, *cut], [*cut, c])]


def draw(r, entry):
    sort = r.choice(["nobody", "ssi", "ssi", "partner", "partner", "partner+ssi", "common child", "grown", "ssi mother", "both parents"]); kids = r.choice([1, 1, 2, 3])
    if sort in ("ssi", "partner+ssi") and r.random() < .35: kids = 0
    size = {"common child": 2, "both parents": 2, "ssi mother": 0}.get(sort, 1) + kids; month = r.choice(["2026-03", "2026-04", "2026-04"]); L = limit(size, month)
    own = r.choice([L, L - .01, L + .01, L + r.uniform(-1, 1), L + r.uniform(-1500, 700), r.uniform(1, L), r.uniform(1, 1.3 * L), r.uniform(1, L), r.uniform(1, 60000)]); own = round(max(own, 1), 2)
    estate = round(r.uniform(.01, own - .01), 2) if entry != "nothing, next year" and r.random() < .2 and own > 1 else None
    own = round(own - (estate or 0), 2)
    big = lambda: round(r.choice([r.uniform(1, 500), r.uniform(100, 9000), r.uniform(100, 9000), r.uniform(5000, 60000), math.exp(r.uniform(0, math.log(800000)))]), 2)
    small = lambda: round(r.choice([r.uniform(1, 2000), r.uniform(1, 2000), r.uniform(1, 20000)]), 2)
    second = round(r.uniform(0, own - .01), 2) if sort in ("common child", "both parents") and own > .02 else 0
    if entry == "only the unit":  # nobody's own accounts are entered
        h = make(sort, [], dict(adult=[], child=[], mother=[]), kids, own, 0, estate); return h
    h = make(sort, split(r, round(own - second, 2)), dict(adult=split(r, big()), child=split(r, small()), mother=split(r, small())), kids, None, second, estate)
    s = round(h["own"] + h["left"] + h["ssi"], 2)
    t = {"to the cent": lambda: s, "a cent less": lambda: round(s - .01, 2), "a cent more": lambda: round(s + .01, 2), "a storage step less": lambda: step(f32(s), False), "whole dollars down": lambda: float(math.floor(s)),
        "nearest dollar": lambda: float(round(s)), "nearest hundred": lambda: float(round(s / 100) * 100), "zero": lambda: 0.0, "far too low": lambda: round(r.choice([s * r.uniform(.02, .98), r.uniform(0, min(s, 9000))]), 2),
        "far too high": lambda: round(r.choice([s * r.uniform(1.02, 2), s + r.uniform(1, 9000)]), 2), "at a limit": lambda: round(max(h["ssi"] + limit(r.choice([h["size"], h["mainsize"]]), month) - (estate or 0) + r.choice([-.01, 0, .01, r.uniform(-1, 1)]), 0), 2)}.get(entry)
    h["total"] = t() if t else None
    if entry == "nothing, parts of a cent":
        for p in h["people"]:
            for k in KINDS:
                if p.get(k): p[k] += r.uniform(-.0049, .0049)
    return h


def tolerance(x): return .005 + (.03 if x > 262144 else .008 if x > 131072 else .004 if x > 65536 else 0) * (2 if x > 524288 else 1)
def law(h, month, own=None, strict=False):
    """The members' own entries decide. What a total has above everybody's entries counts too, unless strict."""
    s = round(h["own"] + h["left"] + h["ssi"], 2); mine = h["own"] if own is None else own; t = h["total"]
    if t is not None and t > s + tolerance(max(s, t)) and not strict: mine = mine + t - s
    return NEED[h["care"]][h["kids"]] if round(mine + (h["estate"] or 0), 2) <= limit(h["size"], month) else 0


def hand():
    o = lambda adult=0, child=0, mother=0: dict(adult=[adult], child=[child], mother=[mother])
    S = lambda own, child, total=None, kids=1, **k: make("ssi", [own], o(0, child), kids, total, **k)
    P = lambda own, his, total=None, kids=1, **k: make("partner", [own], o(his), kids, total, **k)
    N = lambda own, total=None, kids=1, **k: make("nobody", [own], o(), kids, total, **k)
    real = make("partner+ssi", [], o(0, 1900.30), 1, 1900., estate=15000.25); real["people"][1]["employment_income"] = 48000
    entered = {"1 parent 14,000.40, SSI child 1,900.30, child; 15,900": S(14000.40, 1900.30, 15900.), "2 parent 15,000.00; 16,900.30": S(15000., 1900.30, 16900.30), "3 parent 15,000.01; 16,900.31": S(15000.01, 1900.30, 16900.31),
        "4 parent 14,999.99; 16,900.29": S(14999.99, 1900.30, 16900.29), "5 parent 15,000.00; a cent less, 16,900.29": S(15000., 1900.30, 16900.29), "6 parent 6,000.00; 7,900": S(6000., 1900.30, 7900.), "7 parent 6,100.40; 8,000": S(6100.40, 1900.30, 8000.),
        "8 mother 10,000, child; 10,000 (must not move)": N(10000., 10000.), "9 mother 9,000.40, partner 6,490.30; 15,490": P(9000.40, 6490.30, 15490.), "10 mother 9,000.40, grown daughter 6,490.30; 15,490": make("grown", [9000.40], o(6490.30), 1, 15490.),
        "11 mother 5,000.40, partner 7,000.50, only child on SSI 500.30; 12,501": make("partner+ssi", [5000.40], o(7000.50, 500.30), 0, 12501.), "12 mother 14,000.40, stepfather 1,400, common child 400.30, her child; 15,800": make("common child", [14000.40], o(0, 400.30), 1, 15800., 1400.),
        "13 mother 5,000.40, partner 1,015.30; 6,015": P(5000.40, 1015.30, 6015.), "14 real estate 15,000.25, partner's wages 48,000, SSI child 1,900.30, child; 1,900": real, "15 mother 14,999.99, partner 100, SSI child 1,900.30, child; 17,000.28": make("partner+ssi", [14999.99], o(100., 1900.30), 1, 17000.28),
        "16 mother 16,000, child; 10,000": N(16000., 10000.), "17 mother 15,000.01, child; 15,000": N(15000.01, 15000.), "18 mother 15,000.00, child; 0": N(15000., 0.), "19 mother 15,000.01, child; 0": N(15000.01, 0.), "20 mother 15,000, partner 300,000; 315,000": P(15000., 300000., 315000.), "21 the same; 314,999": P(15000., 300000., 314999.),
        "22 mother 14,999.90, partner 100.40; 15,101 (nearest dollar above)": P(14999.90, 100.40, 15101.), "23 only the unit: 15,000": N(0, 15000.), "24 only the unit: 15,000.01": N(0, 15000.01), "25 only the unit, SSI child: 15,000": S(0, 0, 15000.), "26 only the unit, partner: 15,500": P(0, 0, 15500.),
        "27 mother 8,000, real estate 7,000, child; 7,999": N(8000., 7999., estate=7000.), "28 mother 8,000.01, real estate 7,000, child; 7,999": N(8000.01, 7999., estate=7000.), "29 both parents 15,400.40 and 100, one disabled; 15,000": make("both parents", [15400.40], o(), 1, 15000., 100.), "30 the same with 15,300; 15,000": make("both parents", [15300.], o(), 1, 15000., 100.),
        "31 mother on SSI 9,000, child 8,999.99; 17,000": make("ssi mother", [8999.99], o(0, 0, 9000.), 1, 17000.), "32 the same, child 9,000.01": make("ssi mother", [9000.01], o(0, 0, 9000.), 1, 17000.)}
    none = {"a 7,000.006 + 7,999.986, partner 10,000.006": make("partner", [7000.006, 7999.986], o(10000.006), 1), "b mother 15,000.01, partner 300,000": P(15000.01, 300000.), "c mother 15,000, partner 300,000": P(15000., 300000.), "d mother 10,000, child": N(10000.), "e mother 16,000, child": N(16000.)}
    beside = {**{k + " (nothing entered)": v for k, v in none.items()}, "f the home with a total: mother 9,000, partner 20,000; 29,000": P(9000., 20000., 29000.)}
    later = {"g members entered for 2026 only, 14,900; total 14,900 for 2026 and 2027": N(14900., 14900., years=["2026", "2027"]), "h 10,000 and 10,000 for both years": N(10000., 10000., years=["2026", "2027"])}
    return {"hand, entered": entered, "hand, nothing entered": none, "hand, beside a home with a total": beside, "hand, total for both years": later}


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
                for k in ("ssi", "is_disabled", "employment_income"):
                    if k in p: row[k] = {y: p[k] for y in Y}
                if "ids" in p:
                    for k, x in zip(("parent_1_id", "parent_2_id"), p["ids"]): row[k] = {y: away if x == 99 else first + x - 1 for y in Y}
                s["people"][who] = row
            for u, rows in enumerate(home["returns"]): s["tax_units"][f"h{h}t{u}"] = {"members": [names[i] for i in rows]}
            for u, rows in enumerate(home["couples"] + [[i] for i in range(len(names)) if not any(i in c for c in home["couples"])]): s["marital_units"][f"h{h}m{u}"] = {"members": [names[i] for i in rows]}
            unit = {"members": names}
            if home["total"] is not None: unit["spm_unit_cash_assets"] = {y: home["total"] for y in home["years"] or ["2026"]}
            if home["estate"] is not None: unit["nd_tanf_reported_real_estate_equity"] = {"2026": home["estate"]}
            s["spm_units"][f"h{h}s"] = unit
            s["families"][f"h{h}f"] = {"members": names}; s["households"][f"h{h}h"] = {"members": names, "state_code": {y: "ND" for y in Y}}
        sim = Simulation(situation=s); number = lambda ids: np.array([int(re.match(r"h(\d+)", str(i))[1]) for i in ids])
        order = np.argsort(number(sim.populations["spm_unit"].ids)); house = number(sim.populations["person"].ids); who = np.array([int(str(i).split("p")[1]) for i in sim.populations["person"].ids])
        grid = np.stack([np.asarray(sim.calculate("nd_tanf", m), float)[order] for m in months], 1); ok = np.stack([np.asarray(sim.calculate("nd_tanf_resources_eligible", m), bool)[order] for m in months], 1)
        have = []
        for m in months:
            a = sum(np.round(np.asarray(sim.calculate(k, m[:4]), np.float64), 2) for k in KINDS); mine = np.zeros(len(order))
            for i, home in enumerate(homes[start:start + 400]): mine[i] = a[(house == i) & np.isin(who, home["inside"])].sum()
            have.append(mine)
        result[name] += [dict(tanf=[round(x, 2) for x in g], ok=[bool(x) for x in k], own=[float(x[i]) for x in have]) for i, (g, k) in enumerate(zip(grid.tolist(), ok.tolist()))]
    print(name, len(homes), flush=True)
json.dump(result, open(out, "w"))
'''
ENTRIES = ["to the cent", "a cent less", "a storage step less", "whole dollars down", "zero", "far too low", "at a limit", "nearest dollar", "nearest hundred", "a cent more", "far too high"]


def all_sets(size):
    r = random.Random(13195); A = ["2026-03", "2026-04"]; sets = {}
    for e in ENTRIES: sets["total: " + e] = ([draw(r, e) for _ in range(size)], A)
    sets["only the unit"] = ([draw(r, "only the unit") for _ in range(size)], A)
    for e in ("nothing entered", "nothing, parts of a cent"): sets[e] = ([draw(r, e) for _ in range(size)], A)
    sets["nothing, next year"] = ([draw(r, "nothing, next year") for _ in range(size)], ["2027-04"])
    mixed = [draw(r, "nothing entered") for _ in range(size)]
    for i in range(0, size, 5): mixed[i] = draw(r, "only the unit" if i % 2 else "to the cent")
    sets["mixed run"] = (mixed, A)
    for name, homes in hand().items(): sets[name] = (list(homes.values()), ["2026-03", "2026-04", "2027-04"])
    return sets


if __name__ == "__main__":
    size = int(os.environ.get("SIZE", "700")); word = lambda n: (D / n).read_text().split()[0]; sets = all_sets(size)
    OUT = pathlib.Path(tempfile.mkdtemp()); (OUT / "homes.json").write_text(json.dumps(sets)); (OUT / "child.py").write_text(CHILD); trees = {}
    for name in ("main", "before", "now"):
        trees[name] = where = f"/w/mine-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True)
        for tried in range(3):
            if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
            time.sleep(20)
        subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
        if name != "main": subprocess.run([*git, "apply", "--index", "--whitespace=nowarn", str(D / ("before.patch" if name == "before" else "change.patch"))], check=True)
    print("tree of the new commit", subprocess.run(["git", "-C", trees["now"], "write-tree"], check=True, capture_output=True, text=True).stdout.strip(), "wanted", word("tree.txt"))
    got = {}
    for name, tree in trees.items():  # one after the other
        code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{tree!r}]; sys.argv=['child',{tree!r},{str(OUT / 'homes.json')!r},{str(OUT / (name + '.json'))!r}]; runpy.run_path({str(OUT / 'child.py')!r}, run_name='__main__')"
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True); print(name, "code", done.returncode, (done.stderr[-2500:] if done.returncode else ""), flush=True)
        if done.returncode: sys.exit(1)
        got[name] = json.load(open(OUT / f"{name}.json"))
    V = ("main", "before", "now")
    print("== hand homes: main / before / now for March 2026, April 2026, April 2027; law for March and April 2026; own assets the model has in 2027")
    for name, homes in hand().items():
        print("  ", name)
        for i, (k, h) in enumerate(homes.items()): print("     ", k, "|", *(got[v][name][i]["tanf"] for v in V), "| law", law(h, "2026-03"), law(h, "2026-04"), "| own 2027", round(got["now"][name][i]["own"][2], 2))
    t = collections.defaultdict(collections.Counter); losers = []; apart = collections.Counter(); kinds = collections.Counter(); largest = collections.Counter(); nomatch = []; strict_losers = []; moved = []
    for name, (homes, months) in sets.items():
        if name.startswith("hand"): continue
        for i, h in enumerate(homes):
            for j, month in enumerate(months):
                m, b, c = (got[v][name][i]["tanf"][j] for v in V); s = round(h["own"] + h["left"] + h["ssi"], 2); T = h["total"]
                own = got["now"][name][i]["own"][j] if "parts" in name or "next year" in name else None
                x = law(h, month, own); y = law(h, month, own, True); E = h["estate"] or 0
                mine = h["own"] + (max(T - s, 0) if T is not None else 0) + E
                near = abs(mine - limit(h["size"], month)) < .1
                if near and (max(s, T or 0) > 65536 or "parts" in name or "step" in name):
                    apart[name, "right" if abs(c - x) < .5 else "wrong now and on main" if (c > 0) == (m > 0) else "wrong now, main paid" if m else "wrong now, main paid nothing"] += 1; continue
                for key in ((name, "all"), ("every set", h["sort"]), ("every set", "all"), ("every set, " + ("with" if E else "without") + " real estate", "all")):
                    q = t[key]; q["home-months"] += 1; q["right in both" if abs(m - x) < .5 and abs(c - x) < .5 else "only now" if abs(c - x) < .5 else "only on main" if abs(m - x) < .5 else "in neither"] += 1
                    q["further"] += abs(c - x) > abs(m - x) + .5; q["nearer"] += abs(c - x) < abs(m - x) - .5; q["further, commit before"] += abs(b - x) > abs(m - x) + .5; q["right before, wrong now"] += abs(b - x) < .5 < abs(c - x); q["wrong before, right now"] += abs(c - x) < .5 < abs(b - x)
                    q["moved by this commit"] += abs(b - c) > .001; q["further, members' entries only"] += abs(c - y) > abs(m - y) + .5; q["that, commit before"] += abs(b - y) > abs(m - y) + .5; q["total below"] += T is not None and T < s - .005; q["total above"] += T is not None and T > s + .005
                text = (name, h["sort"], month, "children", h["kids"], "own", h["own"], "left out", h["left"], "SSI", h["ssi"], "estate", E, "total", T, "main", m, "before", b, "now", c, "law", x)
                if abs(c - x) > abs(m - x) + .5: losers.append(text); kinds[name, h["sort"], month] += 1; largest[name] = max(largest[name], round(12 * abs(c - x)))
                if abs(c - y) > abs(m - y) + .5: strict_losers.append((*text, "strict", y))
                if abs(b - c) > .001 and name in ("only the unit", "nothing entered", "nothing, parts of a cent", "nothing, next year", "total: to the cent", "total: a cent more", "total: far too high"): moved.append(text)
                if c and abs(c - NEED[h["care"]][h["kids"]]) > .5 and len(nomatch) < 8: nomatch.append((name, h["sort"], month, h["kids"], "main", m, "now", c, "table", NEED[h["care"]][h["kids"]]))
    print("== counts, a home counts once a month")
    for k, v in t.items(): print("  ", " | ".join(k), {a: b for a, b in v.items() if b})
    print("== listed apart: within ten cents of the limit beside amounts that lose cents in storage", {" | ".join(k): v for k, v in apart.items()})
    print("== grants now that aren't the table's", nomatch)
    print("== moved by this commit though the total isn't below the members' entries, or nothing or only the unit is entered", len(moved)); [print("     ", *x) for x in moved[:20]]
    print("== further from the law than on main:", len(losers), {" | ".join(k): v for k, v in kinds.items()}, "largest a year", dict(largest)); [print("     ", *x) for x in losers[:100]]
    print("== further than on main if only the members' entries count, also beside a higher total:", len(strict_losers), collections.Counter((x[0], x[1]) for x in strict_losers)); [print("     ", *x) for x in strict_losers[:40]]
    TEST = "policyengine_us/tests/policy/baseline/gov/states/nd/dhs/tanf"; new = f"{TEST}/nd_tanf_resources_eligible_april_2026.yaml"
    def tests(tree, paths, label):
        code = f"import sys,os; sys.path[:0]=[{CORE!r},{tree!r}]; os.chdir({tree!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({tree!r}, p) for p in {paths!r}], {{'verbose': False}}))"
        done = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True); print("==", label, "code", done.returncode)
        for line in (done.stdout + done.stderr).splitlines():
            if any(w in line for w in ("FAILED", " passed", " failed", "AssertionError", "differs", "rror:")): print("  ", line[:300])
        if done.returncode not in (0, 1): print((done.stdout + done.stderr)[-1200:])
    tests(trees["now"], [new], "the asset test file on the new commit")
    shutil.copy(f"{trees['now']}/{new}", f"{trees['before']}/{new}"); tests(trees["before"], [new], "the new commit's asset test file on the formulas before")
