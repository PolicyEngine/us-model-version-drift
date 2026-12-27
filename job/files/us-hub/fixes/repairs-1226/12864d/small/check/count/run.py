"""On a GitHub runner: main, the public commit and the new commit as three trees; my homes drawn there; counts by kind; and the new Indiana cases on the public commit's formulas."""
import collections, json, os, pathlib, re, shutil, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(os.environ["PROBEDIR"]); W = pathlib.Path("/w/tmp/count"); W.mkdir(parents=True, exist_ok=True); HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import homes as h, named
word = lambda n: (F / n).read_text().split()[0]
def git(t, *a): return subprocess.run(["git", "-C", str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
def tree(name, sha, patch=False):
    t = pathlib.Path("/w/tree-" + name); subprocess.run(["git", "init", "-q", str(t)], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", str(t), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(20)
    git(t, "checkout", "-q", "FETCH_HEAD"); print(name, git(t, "rev-parse", "HEAD"), flush=True)
    if patch: git(t, "apply", "--index", str(F / "change.patch")); have = git(t, "write-tree"); print(name, "is the commit's tree:", have == word("tree.txt"), have, flush=True); assert have == word("tree.txt")
    return t
TR = dict(main=tree("main", word("main")), old=tree("old", word("base")), new=tree("new", word("base"), True)); SETS = []; CS = []
for y, n in ((2026, 4000), (2027, 4000), (2025, 800), (2023, 400), (2021, 400), (2020, 400)):
    for b in range(0, n, 200): hs = [h.home(y, b // 200 % 2 == 0) for _ in range(200)]; SETS.append((f"{y} {b // 200}", hs)); CS.append(h.case(hs, y, f"{y} {b // 200}"))
for n, one, *_ in named.N: CS.append(h.case([one], one["year"], "named " + n))
(W / "cases.json").write_text(json.dumps(CS)); X = {}
for t, p in TR.items(): subprocess.run([sys.executable, "-I", "-B", str(HERE / "sim.py"), str(p), CORE, str(W / "cases.json"), str(W / f"{t}.json")], check=True); X[t] = json.loads((W / f"{t}.json").read_text())
C = collections.Counter(); K = collections.defaultdict(collections.Counter); big = collections.defaultdict(float); shown = 0
def show(*a):
    global shown
    shown += 1
    if shown <= 120: print("   e.g.", *a)
for name, hs in SETS:
    i = 0
    for o in hs:
        n = len(o["units"]); m, q, w = (X[t][name][i:i + n] for t in ("main", "old", "new")); i += n; y = o["year"]; mixed = len({u["dw"] for u in o["units"]}) > 1
        away = any(h.out(p) and any(r["age"] >= 18 and not h.out(r) for r in u["people"]) for u in o["units"] for p in u["people"])
        if y < 2026: C[y, "somebody in the SPM unit is left out" if away else "nobody left out", "moves" if m != w else "as on main", "old = new" if q == w else "OLD DIFFERS"] += 1
        if y == 2025:
            hand = h.alone(o); C["2025 main as by my hand", None if None in hand else hand == m] += 1
            law = [h.one_award(y, [p for p in u["people"] if not h.out(p)] or u["people"], [u], o["rent"], False) if any(p["age"] >= 18 and not h.out(p) for p in u["people"]) else None for u in o["units"]]
            C["2025 now as by my hand", None if None in law else law == w] += 1; continue
        if y < 2025: continue
        hand = h.alone(o); C["main as by my hand", None if None in hand else hand == m] += 1; hand != m and None not in hand and show("MAIN DIFFERS", y, hand, m, h.show(o)); k = h.open_kinds(o); a, b, z = sum(m), sum(w), sum(q)
        if not k:
            law = h.settled_law(o)
            if law in (None, "nobody"): C["settled, not worked out", law] += 1; continue
            g = K["settled, a unit of minors has a bill" if h.minor_pays(o) else "settled"]; g["further than main"] += abs(b - law) > abs(a - law); big["up"] = max(big["up"], b - a); big["down"] = max(big["down"], a - b); g[{(1, 1): "right in both", (0, 1): "right only now", (1, 0): "right only on main", (0, 0): "right in neither"}[int(a == law), int(b == law)]] += 1; g["old differs"] += q != w
            if b != law and not h.minor_pays(o): show("SETTLED, NOT RIGHT NOW", y, a, z, b, law, h.show(o))
            continue
        key = " + ".join(sorted(k)); g = K[key]; g["homes"] += 1; g["as on main, every SPM unit"] += m == w; g["old was not as on main"] += m != q
        if m != w: g["moves, dwelling types differ" if mixed else "MOVES, one dwelling type"] += 1; big[key] = max(big[key], abs(a - b)); mixed or show("KEPT HOME MOVES", key, y, m, q, w, h.show(o))
        if k == {"student"}:
            e, r = h.student_readings(o)
            if None in (e, r): continue
            for t, v in (("if on exchange", e), ("if roommates", r)): g[t + ": right now"] += b == v; g[t + ": further than main now"] += abs(b - v) > abs(a - v); g[t + ": further than main at the commit before"] += abs(z - v) > abs(a - v)
            g["both readings agree and it isn't what the home keeps"] += e == r != b
print("\n##### counts", "settled homes: up at most", big["up"], "down at most", big["down"]); [print("  ", *a[0] if isinstance(a[0], tuple) else a[0], a[1]) for a in sorted(C.items(), key=str)]
for key, g in sorted(K.items(), key=lambda x: -sum(x[1].values())): print("\n##", key, "| largest move", big[key]); print("   ", "; ".join(f"{a} {b}" for a, b in g.items()))
print("\n##### my named homes: main | commit before | now | by hand: main, now")
for n, one, law, hm, hw in named.N: x = [X[t]["named " + n] for t in ("main", "old", "new")]; print("  ", "OK  " if x[2] == hw and hm in (None, x[0]) else "DIFF", n, *x, "|", hm, hw)
E = "policyengine_us/tests/policy/baseline/gov/states/in/ihcda/eap"; shutil.rmtree(TR["old"] / E); shutil.copytree(TR["new"] / E, TR["old"] / E)
r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {str(TR['old'])!r}]\nos.chdir({str(TR['old'])!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [{str(TR['old'] / E)!r}], {{'verbose': False}}))"], capture_output=True, text=True); out = re.sub(r"\x1b\[[0-9;]*m", "", r.stdout + r.stderr)
print("\n##### the new Indiana cases on the formulas of the commit before: rc", r.returncode, re.findall(r"\d+ (?:passed|failed)[^\n]*", out)[-1:]); print("\n".join(l[:300] for l in out.splitlines() if re.search(r"FAILED|AssertionError|Case \d+.*|differs from", l))[:5000])
