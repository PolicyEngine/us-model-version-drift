"""Georgia cash aid for made-up families in three versions (main, the change with its first repairs, the change now) against a hand rule. Prints counts; brings no amounts of single homes back beyond the short lists."""
import collections, json, os, pathlib, shutil, subprocess, sys, time
F = pathlib.Path(os.environ["PROBEDIR"]); CORE = next(p for p in sys.path if "/runtime/core-" in p)
sys.path.insert(0, str(F))
from homes import draw, law
word = lambda n: (F / n).read_text().split()[0]
URL = "https://github.com/PolicyEngine/policyengine-us"
def tree(name, sha, patch=None, also=(), is_tree=None):
    T = f"/w/tree-{name}"; g = lambda *a: subprocess.run(["git", "-C", T, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", T], check=True)
    for s in (*also, sha):
        for tried in range(3):
            if not subprocess.run(["git", "-C", T, "fetch", "-q", "--depth", "1", URL, s]).returncode: break
            time.sleep(20)
    g("checkout", "-q", sha)
    if patch:
        g("apply", "--index", str(F / patch)); have = g("write-tree"); print(name, "tree is the commit's tree:", have == word(is_tree), flush=True)
        if have != word(is_tree): sys.exit("another tree")
        g("-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "state")
    return T
MAIN, OLD = word("main"), word("on-github")
trees = {"main": tree("main", MAIN), "before": tree("before", OLD, "before.patch", is_tree="before-tree.txt"), "now": tree("now", OLD, "now.patch", (MAIN,), "now-tree.txt")}
print("main", MAIN, "| on GitHub", OLD, "| with the first repairs", word("before"), "| now", word("head"), flush=True)
for ref in (OLD,):
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys, os\nsys.path[:0] = [{CORE!r}, {trees['now']!r}]\nos.chdir({trees['now']!r})\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {ref!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"], capture_output=True, text=True)
    print("##### check-formulas against", ref[:10], "rc", r.returncode, (r.stdout + r.stderr)[-1500:], flush=True)
CASES = "policyengine_us/tests/policy/baseline/gov/states/ga/dfcs/tanf/income/ga_tanf_childcare_deduction_by_person.yaml"
for n in ("main", "before"):   # the change's own cases on the two older versions
    shutil.copy(f"{trees['now']}/{CASES}", "/w/tmp/cases.yaml")
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys, os\nsys.path[:0] = [{CORE!r}, {trees[n]!r}]\nos.chdir({trees[n]!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), ['/w/tmp/cases.yaml'], {{'verbose': False}}))"], capture_output=True, text=True)
    t = (r.stdout + r.stderr).splitlines(); print("##### the change's cases on", n, "rc", r.returncode, *[x[:200] for x in t if x.startswith(("FAILED", "ERROR")) or " passed" in x or " failed" in x], sep="\n", flush=True)
YEARS = ["2025", "2026"]; R = {}
def start(n): return subprocess.Popen([sys.executable, "-I", "-B", str(F / "amounts.py"), trees[n], CORE, f"/w/tmp/{n}.json", *YEARS])
for pair in (("main", "before"), ("now",)):
    P = [(n, start(n)) for n in pair]
    for n, p in P:
        if p.wait(): sys.exit(f"{n} ended with {p.returncode}")
        R[n] = json.load(open(f"/w/tmp/{n}.json"))
H = draw(); L = {h["i"]: law(h) for h in H}
print("policyengine-core", {n: R[n]["core"] for n in R}, "| homes", len(H), "| years", YEARS)
for y in YEARS:
    for n in R:
        a, b, c = (R[n][y][k] for k in ("one", "beside", "alone"))
        print(y, n, "homes whose grant another home before them changes:", sum(a[i] != b[i] for i in a), "| alone differs:", sum(a[i] != c[i] for i in c), "of", len(c), "| not the hand rule:", sum(abs(a[str(h["i"])] - L[h["i"]]) > .5 for h in H))
def table(x, y):
    print(f"\n##### {x} -> {y}: household-years nearer / further / as far; sum and largest of each")
    T = collections.defaultdict(lambda: [0, 0, 0., 0., 0, 0., 0., 0])
    lost = []
    for yr in YEARS:
        for h in H:
            i = str(h["i"]); u, v, w = R[x][yr]["one"][i], R[y][yr]["one"][i], L[h["i"]]
            for t in (T[h["kind"]], T["ALL"], T["ALL BUT EXAMPLES AND LIMITS"] if not h["kind"].startswith(("example", "limit", "the same,")) else [0] * 8):
                t[0] += 1
                if abs(u - v) < .5: continue
                d = abs(u - w) - abs(v - w)
                if d > .5: t[1] += 1; t[2] += d; t[3] = max(t[3], d)
                elif d < -.5: t[4] += 1; t[5] -= d; t[6] = max(t[6], -d)
                else: t[7] += 1
            if abs(u - v) >= .5 and abs(v - w) - abs(u - w) > .5: lost.append((h["kind"], yr, u, v, w, i))
    for k, t in T.items(): print(f"{k}: {t[0]} | nearer {t[1]} (${t[2]:,.0f}, most ${t[3]:,.0f}) | further {t[4]} (${t[5]:,.0f}, most ${t[6]:,.0f}) | as far {t[7]}")
    seen = collections.Counter()
    for k, yr, u, v, w, i in lost:
        seen[k] += 1
        if yr == "2026" and seen[k] <= 12: print("  further:", k, yr, u, v, w, "home", i, H[int(i)]["how"], " ; ".join(",".join(f"{a}={z}" for a, z in p.items() if z not in (False, None, []) and a != "kind") for p in H[int(i)]["people"]))
table("main", "before"); table("before", "now"); table("main", "now")
print("\n##### now, not the hand rule, 2026: kind, homes, largest gap, one home")
W = collections.defaultdict(list)
for h in H:
    d = R["now"]["2026"]["one"][str(h["i"])] - L[h["i"]]
    if abs(d) > .5: W[h["kind"]].append((abs(d), R["main"]["2026"]["one"][str(h["i"])], R["now"]["2026"]["one"][str(h["i"])], L[h["i"]], h["how"], json.dumps(h["people"])[:600]))
for k, v in W.items(): print(k, len(v), "same as main:", sum(a[1] == a[2] for a in v), max(v))
print("\n##### examples and limits: kind, year, main, before, now, law")
for h in H:
    if h["kind"].startswith(("example", "limit", "the same,")): print(h["kind"], *[(y, *[R[n][y]["one"][str(h["i"])] for n in ("main", "before", "now")]) for y in YEARS], L[h["i"]])
print("\n##### unmarried parents:", sum(any(p["n"] == "p2" and not p.get("spouse") for p in h["people"]) for h in H if not h["kind"].startswith(("example", "limit", "the same"))), "homes, a return each:", sum(any(p["n"] == "p2" and p.get("own") for p in h["people"]) for h in H if not h["kind"].startswith(("example", "limit", "the same"))))
print("kinds whose results 2025 and 2026 differ:", sorted({h["kind"] for h in H if any(abs(R[n]["2025"]["one"][str(h["i"])] - R[n]["2026"]["one"][str(h["i"])]) > .5 for n in R)}))
subprocess.run(["git", "-C", trees["main"], "apply", "--index", str(F / "joined.patch")], check=True)
have = subprocess.run(["git", "-C", trees["main"], "write-tree"], capture_output=True, text=True).stdout.strip(); print("newest main with the change is the joined tree:", have == word("joined-tree.txt"), flush=True)
r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys, os\nsys.path[:0] = [{CORE!r}, {trees['main']!r}]\nos.chdir({trees['main']!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), ['policyengine_us/tests/policy/baseline/gov/states/ga/dfcs/tanf'], {{'verbose': False}}))"], capture_output=True, text=True)
print("##### Georgia's cash aid folder on newest main with the change: rc", r.returncode, *[x[:200] for x in (r.stdout + r.stderr).splitlines() if x.startswith(("FAILED", "ERROR")) or " passed" in x or " failed" in x], flush=True)
print("COUNT DONE")
T = os.environ.get("TESTSDIR")
if T:
    remote = "/w/us-hub/scripts/gh_run/local_remote.py"
    for t in trees.values(): shutil.rmtree(t)
    code = subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys, runpy\nsys.path[:0] = [{CORE!r}]\nrunpy.run_path({remote!r}, run_name='__main__')"], env={**os.environ, "PROBEDIR": T, "AT": "head"}).returncode
    print("tests rc", code); sys.exit(code)
