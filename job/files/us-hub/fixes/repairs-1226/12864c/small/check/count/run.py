"""On a GitHub runner: main and the new commit as two trees; 6,000 mixed homes for 2026 and 2027 and 600 for 2025; counts by kind."""
import collections, json, os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(os.environ["PROBEDIR"]); W = pathlib.Path("/w/tmp/count"); W.mkdir(parents=True, exist_ok=True); HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import law
word = lambda n: (F / n).read_text().split()[0]
def git(tree, *a): return subprocess.run(["git", "-C", str(tree), *a], check=True, capture_output=True, text=True).stdout.strip()
def tree(name, patch):
    t = pathlib.Path("/w/tree-" + name); subprocess.run(["git", "init", "-q", str(t)], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", str(t), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
        time.sleep(20)
    git(t, "checkout", "-q", "FETCH_HEAD")
    if patch: git(t, "apply", "--index", str(F / "change.patch")); have = git(t, "write-tree"); print("the commit's tree:", have == word("tree.txt"), have, flush=True); assert have == word("tree.txt")
    return t
HOMES = []; CS = []
for y, n in ((2026, 3000), (2027, 3000), (2025, 600)):
    H = [law.draw_home(y) for _ in range(n)]
    for b in range(0, n, 200): CS.append(law.case(H[b:b + 200], y, f"{y} {b // 200}")); HOMES.append((f"{y} {b // 200}", H[b:b + 200]))
(W / "cases.json").write_text(json.dumps(CS)); X = {}
for t, p in (("base", False), ("new", True)): subprocess.run([sys.executable, "-I", "-B", str(HERE / "sim.py"), str(tree(t, p)), CORE, str(W / "cases.json"), str(W / f"{t}.json")], check=True); X[t] = json.loads((W / f"{t}.json").read_text())
C = collections.Counter(); K = collections.defaultdict(collections.Counter); big = collections.defaultdict(float); eg = collections.defaultdict(list); shown = 0
for name, H in HOMES:
    i = 0
    for h in H:
        n = len(h["units"]); m, w = X["base"][name][i:i + n], X["new"][name][i:i + n]; i += n
        if h["year"] == 2025:
            sure = any(p["prison"] or (p["foster"] and p["age"] < 18) for u in h["units"] for p in u); C["2025", "has a foster child or a person in prison" if sure else "neither", "moves" if m != w else "same"] += 1; continue
        hand = law.main_law(h); C["main as by my hand", None if None in hand else hand == m] += 1; RD = law.readings(h); f = law.features(h); key = " + ".join(sorted(f)) or "settled"; a, b = sum(m), sum(w)
        if RD is None or None in RD.values(): C["not worked out"] += 1; continue
        k = K[key]; k["homes"] += 1; k["moves"] += m != w; v = set(RD.values())
        k["now right in some reading"] += b in v; k["main right in some reading"] += a in v; k["now right in every reading"] += v == {b}; k["main right in every reading"] += v == {a}
        worse = [(abs(b - r) - abs(a - r), abs(b - r), t, r) for t, r in RD.items() if abs(b - r) > abs(a - r)]; k["further than main in some reading"] += bool(worse); k["further than main in every reading"] += len(worse) == len(RD)
        lost = a in v and b not in v; k["main right in some reading, now in none"] += lost
        if worse: big[key] = max(big[key], max(x[1] for x in worse))
        if (len(worse) == len(RD) or lost or (not f and v != {b})) and len(eg[key]) < 3: eg[key].append((h["year"], a, b, sorted(v), law.show(h)))
for a, b in sorted(C.items(), key=str): print(a, b)
for key, k in sorted(K.items(), key=lambda x: -x[1]["homes"]): print("\n##", key, "| largest distance now where further than main", big[key]); print("   ", "; ".join(f"{a} {b}" for a, b in k.items() if b)); shown += len(eg[key]) if shown < 150 else 0; [print("      e.g.", *e) for e in eg[key] if shown < 153]
