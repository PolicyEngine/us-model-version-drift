"""On a GitHub runner: main, the change before the repair and the change now (both joined with main) on the same made-up homes, then the formula check."""
import collections, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(__file__).parent
base = (F / "base.txt").read_text().split()[0]
run = lambda *a, **k: subprocess.run(a, check=True, capture_output=True, text=True, **k).stdout.strip()
T = {n: f"/w/tree-{n}" for n in ("main", "before", "now")}
run("git", "init", "-q", T["main"])
for tried in range(3):
    if not subprocess.run(["git", "-C", T["main"], "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode:
        break
    time.sleep(20)
run("git", "-C", T["main"], "checkout", "-q", "FETCH_HEAD")
for n in ("before", "now"):
    run("git", "-C", T["main"], "worktree", "add", "-q", "--detach", T[n], "FETCH_HEAD")
    run("git", "-C", T[n], "apply", "--index", str(F / f"{n}.patch"))
    print(n, "is the commit's tree:", run("git", "-C", T[n], "write-tree") == (F / f"{n}.tree.txt").read_text().split()[0], flush=True)
run("git", "-C", T["now"], "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "change")
os.makedirs("/w/count", exist_ok=True)
jobs = {n: subprocess.Popen([sys.executable, "-I", "-B", str(F / "worker.py"), T[n], CORE, f"/w/count/{n}.jsonl", "probe" if n == "main" else "no"], stdout=open(f"/w/count/{n}.log", "w"), stderr=subprocess.STDOUT) for n in T}
for n, j in jobs.items():
    print("##### worker", n, "rc", j.wait())
    text = open(f"/w/count/{n}.log").read()
    print(text[-14000:] if n == "main" else text[:700] + text[-120:], flush=True)
code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {T['now']!r}]\nos.chdir({T['now']!r})\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {base!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
print("SUMMARY: check-formulas rc", subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode, flush=True)

R = {n: [json.loads(l) for l in open(f"/w/count/{n}.jsonl")] for n in T}
PATTERNS, HOMES = json.load(open("/w/count/main.jsonl.homes"))
assert all(open(f"/w/count/{n}.jsonl.homes").read() == open("/w/count/main.jsonl.homes").read() for n in T)
C, kinds, moved, stops = collections.Counter(), {}, [], collections.Counter()
for m, b, w in zip(R["main"], R["before"], R["now"], strict=True):
    y, k = m[:2]
    assert b[:2] == w[:2] == [y, k]
    era = "1991-2009" if y < 2010 else "2010-2014" if y < 2015 else "2015-2016"
    homes = HOMES[k]
    for name in m[2]:
        a, o, z = m[2][name], b[2][name], w[2][name]
        ok = [not isinstance(v, str) for v in (a, o, z)]
        if name in ("fcc_fpg_ratio", "fcc_gross_income_person"):
            stops.update((n, name, v.replace(f"{y}-01-01", "YEAR")) for n, v in (("main", a), ("before", o), ("now", z)) if isinstance(v, str))
        C[era, name, "main gives", len(homes) * ok[0]] += 0
        C[era, name, "homes: main gives"] += len(homes) * ok[0]
        C[era, name, "homes: before gives"] += len(homes) * ok[1]
        C[era, name, "homes: now gives"] += len(homes) * ok[2]
        if ok[0] and not ok[2]:
            C[era, name, "homes: NOW STOPS WHERE MAIN GIVES"] += len(homes)
        if ok[0] and ok[2] and a != z:
            C[era, name, "values: NOW MOVED FROM MAIN"] += sum(p != q for p, q in zip(a, z))
        if ok[0] and ok[1] and a != o:
            C[era, name, "values: before moved from main"] += sum(p != q for p, q in zip(a, o))
        if ok[1] and not ok[2]:
            C[era, name, "homes: before gave, now stops as on main"] += len(homes)
    # by law before December 2016: all income of every member
    get = lambda v, i, n: None if isinstance(v, str) else round(sum(v[i:i + n]), 2)
    i = 0
    for h, one in enumerate(homes):
        n = len(one["people"])
        law = round(sum(p["wages"] + p["interest"] + p["ss"] for p in one["people"]), 2)
        a, o, z = (get(v[2]["fcc_gross_income_person"], i, n) for v in (m, b, w))
        i += n
        pat = (PATTERNS[k][0], PATTERNS[k][1] if isinstance(PATTERNS[k][1], str) else "random parts")
        kind = ("same as main" if a is not None and z == a else "stops as on main" if a is None and z is None else "new, as by law" if a is None and abs(z - law) < 0.02 else "new, below the law" if a is None and z < law else "new, above" if a is None else "MOVED")
        kinds.setdefault((era, pat, kind), []).append(None if z is None else round(law - z, 2))
        was = "before: " + ("stops" if o is None else "as main" if a is not None and abs(o - a) < 0.02 else "moved from main" if a is not None else "new")
        C[era, "home income", kind, was] += 1
        if k < 10 and h < 3 and y in (1995, 2009, 2010, 2012, 2014) and k in (1, 3, 4):
            moved.append((y, PATTERNS[k], h, "main", a, "before", o, "now", z, "law", law, "ratio", *(None if isinstance(v[2]["fcc_fpg_ratio"], str) else v[2]["fcc_fpg_ratio"][h] for v in (m, b, w))))
print("homes", sum(map(len, HOMES)), "years 1991-2016, seed 13403")
for key, n in sorted(C.items(), key=str):
    if n:
        print(n, *key, sep=" | ")
print("## kinds of household-years by era, entries (gross income, parts) and result now; count, share with dependents' income missing, largest gap to the law")
for key, gaps in sorted(kinds.items(), key=str):
    g = [x for x in gaps if x is not None]
    print(len(gaps), key, "gap over 1 cent:", sum(abs(x) > 0.02 for x in g), "largest", max(g, default=None))
print("## stops, by version")
for key, n in stops.most_common(30):
    print(n, key)
print("## named homes")
for row in moved:
    print(*row)
