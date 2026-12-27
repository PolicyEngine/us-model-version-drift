"""On a GitHub runner: core's formula check on a commit rebuilt from a base and a patch, then the CalEITC of drawn homes at both, against the FTB tables."""
import json, math, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"]); T = {"base": "/w/tree-base", "head": "/w/tree-head"}
word = lambda n: (F / n).read_text().split()[0]
def git(tree, *a): return subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
for at, tree in T.items():
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
        time.sleep(20)
    git(tree, "checkout", "-q", "FETCH_HEAD")
git(T["head"], "apply", "--index", str(F / "change.patch"))
print("tree is the commit's tree:", git(T["head"], "write-tree") == word("tree.txt"), "head", word("head"), "base", word("base"), flush=True)
git(T["head"], "-c", "user.name=test", "-c", "user.email=test@example.org", "commit", "-q", "-m", "change")
def run(tree, code): return subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n" + code]).returncode
r = run(T["head"], f"sys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {word('base')!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())")
print("SUMMARY: formula check", "passed" if r == 0 else f"FAILED, code {r}", flush=True)
D = {}
for at, tree in T.items():
    c = run(tree, f"sys.argv = ['homes.py', '/w/{at}.json', {str(F / 'tables.json')!r}]\nexec(compile(open({str(F / 'homes.py')!r}).read(), 'homes.py', 'exec'))")
    if c: sys.exit(f"homes at {at}: code {c}")
    D[at] = json.load(open(f"/w/{at}.json"))
tab = {int(y): t for y, t in json.load(open(F / "tables.json")).items()}
def look(y, k, x):
    if x <= 0: return 0
    return next((r[2 + min(k, 3)] for r in tab[y] if r[0] <= math.ceil(x) <= r[1]), 0)
b, h = D["base"], D["head"]
print("== 2,000 drawn homes, 2025")
A, H = b["drawn_out"], h["drawn_out"]; rows = []
for i, d in enumerate(b["drawn"]):
    k = len(d["ages"]); e, g = A["ca_eitc_earned_income"][i], A["adjusted_gross_income"][i]
    t = min(look(2025, k, e), look(2025, k, max(e, g))); rows.append((k, e, g, A["ca_eitc"][i], H["ca_eitc"][i], t))
print("child counts as drawn:", all(int(c) == len(d["ages"]) for c, d in zip(A["ca_eitc_child_count"], b["drawn"])), "| other income in", sum(d["pension"] > 0 for d in b["drawn"]))
for k in (0, 1, 2, 3, None):
    s = [r for r in rows if k in (None, r[0])]
    near = [r for r in s if abs(r[4] - r[5]) < abs(r[3] - r[5]) - 5e-4]; far = [r for r in s if abs(r[4] - r[5]) > abs(r[3] - r[5]) + 5e-4]
    print(f"children {k}: homes {len(s)} nearer {len(near)} further {len(far)} same {len(s) - len(near) - len(far)} | mean distance before {sum(abs(r[3]-r[5]) for r in s)/len(s):.3f} now {sum(abs(r[4]-r[5]) for r in s)/len(s):.3f} | mean signed before {sum(r[3]-r[5] for r in s)/len(s):+.3f} now {sum(r[4]-r[5] for r in s)/len(s):+.3f} | moved {sum(abs(r[4]-r[3])>5e-4 for r in s)} change from {min(r[4]-r[3] for r in s):+.2f} to {max(r[4]-r[3] for r in s):+.2f} | largest distance now {max(abs(r[4]-r[5]) for r in s):.2f} before {max(abs(r[3]-r[5]) for r in s):.2f}")
far = [r for r in rows if abs(r[4] - r[5]) > abs(r[3] - r[5]) + 5e-4]
half = lambda r: ((r[1] if r[1] >= r[2] else r[2]) - 1) % 50
print("further homes by place in the $50 band, first half / second half:", sum(half(r) < 25 for r in far), sum(half(r) >= 25 for r in far), "largest growth of the distance", max((abs(r[4]-r[5]) - abs(r[3]-r[5]) for r in far), default=0))
for r in sorted(far, key=lambda r: abs(r[3]-r[5]) - abs(r[4]-r[5]))[:12]: print("  further", [round(x, 3) for x in r])
print("YCTC change", max(abs(x - y) for x, y in zip(A["ca_yctc"], H["ca_yctc"])), "FYTC change", max(abs(x - y) for x, y in zip(A["ca_foster_youth_tax_credit"], H["ca_foster_youth_tax_credit"])))
print("== listed homes: year, children, earnings, before, now, table")
for p, q in zip(b["listed"], h["listed"]): print(" ", *p[:3], round(p[3], 4), round(q[3], 4), look(p[0], p[1], p[2]) if p[0] in tab else "-")
print("== every band at its middle, to the dollar")
for y in tab:
    for k in range(4):
        f = lambda d: [d["middle"][str(y)][4 * i + k] for i in range(len(tab[y]))]
        v = [r[2 + k] for r in tab[y]]; m0 = sum(math.floor(a + .5) == t for a, t in zip(f(b), v)); m1 = [(r[0], r[2 + k], round(a, 2)) for a, r in zip(f(h), tab[y]) if math.floor(a + .5) != r[2 + k]]
        print(f"  {y} children {k}: before {m0} now {len(v) - len(m1)} of {len(v)}, others {m1[:4]}, largest distance before {max(abs(a - t) for a, t in zip(f(b), v)):.2f}")
print("== edge, one child of 4, wages 10,000 and pension, 2025"); 
for d, *z in zip(h["edge"][0], b["edge"][1]["ca_eitc"], h["edge"][1]["ca_eitc"], b["edge"][1]["ca_yctc"], h["edge"][1]["ca_yctc"]): print("  AGI", 10_000 + d["pension"], "credit", round(z[0], 3), round(z[1], 3), "YCTC", round(z[2], 2), round(z[3], 2))
print("== parameters")
for p in h["param"]: print(" ", p, "BEFORE", b["param"][p], "NOW", h["param"][p])
print("SUMMARY: count done")
sys.exit(r)
