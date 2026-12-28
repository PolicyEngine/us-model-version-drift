"""On a GitHub runner: made-up California homes at main, at 97eb10d412, at its join with main and at the new commit against a hand rule, then the formula check, the reform files in pieces and the test folders of the programs that main changed."""
import json, os, pathlib, re, subprocess, sys, time
from collections import defaultdict
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"]); word = lambda n: (F / n).read_text().split()[0]
NAMES = {"main": "main", "old": "97eb10d412", "joined": "97eb10d412 joined with main", "now": "new commit"}
TREES = {n: f"/w/tree-{n}" for n in NAMES}
def git(tree, *a): return subprocess.run(["git", "-C", tree, "-c", "user.name=t", "-c", "user.email=t@example.org", *a], check=True, capture_output=True, text=True).stdout.strip()
def fetch(tree, sha):
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(4):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(20)
    git(tree, "checkout", "-q", "FETCH_HEAD"); assert git(tree, "rev-parse", "HEAD") == sha
for n, tree in TREES.items():   # each folder of texts: base-N, N.patch, tree-N
    fetch(tree, word("base-old" if n == "old" else "base"))
    if n == "main": continue
    git(tree, "apply", "--index", str(F / f"{n}.patch")); same = git(tree, "write-tree") == word(f"tree-{n}")
    print(NAMES[n], word(f"head-{n}"), "is the commit's tree:", same, flush=True)
    if not same: sys.exit("another tree")
    git(tree, "commit", "-q", "-m", n)
sys.path.insert(0, str(F)); sys.dont_write_bytecode = True
import homes as H
bad, passed, HEAD = [], 0, TREES["now"]
drawn = H.homes(); rows = H.fixed(len(drawn)); json.dump(drawn + rows, open("/w/homes.json", "w")); print(len(drawn), "homes and", len(rows), "rows", flush=True); every = drawn
for pair in (("main", "now"), ("old", "joined")):
    started = {n: subprocess.Popen([sys.executable, "-I", "-B", str(F / "sim.py"), TREES[n], CORE, "/w/homes.json", f"/w/{n}.json", "no" if n == "main" else "yes"], stdout=open(f"/w/{n}.log", "w"), stderr=subprocess.STDOUT) for n in pair}
    for n, p in started.items():
        if p.wait(): bad.append(f"count at {n}"); print(open(f"/w/{n}.log").read()[-3000:], flush=True)
        else: print("\n".join(f"{NAMES[n]}: {x}" for x in open(f"/w/{n}.log").read().splitlines() if x.startswith("ENGINE")), flush=True)
def report():
    got = {n: json.load(open(f"/w/{n}.json")) for n in TREES}; I = lambda h: str(h["id"])
    val = lambda n, h, how="together", v="ca_income_tax": got[n][how][I(h)][v]
    for n in TREES:
        for how in got[n]:
            d = [(abs(val(n, h, v=v) - val(n, h, how, v)), h["id"], v) for h in drawn + rows if I(h) in got[n][how] for v in ("ca_income_tax", "ca_eitc", "ca_yctc", "ca_foster_youth_tax_credit", "eitc")]
            if how != "together" and d: print(f"{NAMES[n]}: {how}: {len(d) // 5} homes, largest difference of five amounts to the run together ${max(d)[0]:.4f} (home {max(d)[1]}, {max(d)[2]})")
    wrong = [(h["id"], h["federal"], got["now"]["together"][I(h)]["filing_status"]) for h in drawn + rows if h["federal"] != got["now"]["together"][I(h)]["filing_status"]]
    print("homes whose federal status in the model isn't the intended one:", len(wrong), wrong[:10])
    print("\nROWS: name | main | 97eb10d412 | its join | new commit | by law")
    for h in rows: print("ok " if abs(val("now", h, v=h["read"]) - h["law"]) < (0.05 if h["year"] == 2025 else 0.5) else "!! ", h["note"], "|", " | ".join(f"{val(n, h, v=h['read']):,.2f}" for n in TREES), "|", f"{h['law']:,.2f}")
    kinds = defaultdict(list)
    for h in every: kinds[h["kind"]].append(h)
    ok = lambda n, h: abs(val(n, h) - h["law"]) <= (0.05 if h["year"] == 2025 else 3)
    def table(a, b, sets):
        print(f"\n{NAMES[a]} against {NAMES[b]}: kind: homes | right in both | wrong, then right | wrong in both | right, then wrong | moved | nearer (sum, largest) | further (sum, largest)")
        for k, hs in sets:
            c = defaultdict(int); near, far = [], []
            for h in hs:
                c[ok(a, h), ok(b, h)] += 1; x, z = abs(val(a, h) - h["law"]), abs(val(b, h) - h["law"])
                c["moved"] += abs(val(a, h) - val(b, h)) > 0.005
                if z < x - 0.01: near.append(x - z)
                if z > x + 0.01: far.append(z - x)
            print(k, len(hs), "|", c[True, True], "|", c[False, True], "|", c[False, False], "|", c[True, False], "|", c["moved"], "|", len(near), f"(${sum(near):,.2f}, ${max(near, default=0):,.2f}) |", len(far), f"(${sum(far):,.2f}, ${max(far, default=0):,.2f})")
    sets = [*sorted(kinds.items()), ("ALL", every), ("ALL 2025", [h for h in every if h["year"] == 2025]), ("ALL 2026", [h for h in every if h["year"] == 2026]), ("ALL BLANK with a California entry", [h for h in every if "blank" in h["note"] and h["new"]])]
    for a, b in (("main", "now"), ("main", "old"), ("main", "joined"), ("joined", "now")): table(a, b, sets)
    print("\nCREDITS (earned income, young child, foster youth) of blank returns with a child and a California entry, not federally separate: does the new commit give main's?")
    parents = [h for h in every if "blank" in h["note"] and h["new"] and h["federal"] != "SEPARATE" and any(p.get("child") for p in h["people"])]
    three = lambda n, h: sum(val(n, h, v=v) for v in ("ca_eitc", "ca_yctc", "ca_foster_youth_tax_credit"))
    print(len(parents), "returns, differing from main:", sum(abs(three("main", h) - three("now", h)) > 0.005 for h in parents), "| lost credits at the join:", sum(three("joined", h) < three("main", h) - 0.005 for h in parents))
    entered = [h for h in every if h["new"] and "blank" not in h["note"]]
    print("returns that entered yes or no:", len(entered), "| the new commit differs from the join in:", sum(abs(val("joined", h) - val("now", h)) > 0.005 for h in entered))
    federal = [h for h in every if h["federal"] == "SEPARATE" and h["kind"].startswith("federal")]
    print("federal separate returns:", len(federal), "| credits differ from main:", sum(abs(three("main", h) - three("now", h)) > 0.005 or abs(val("main", h, v="eitc") - val("now", h, v="eitc")) > 0.005 for h in federal))
    blank = [h for h in every if h["kind"] == "low-income parent, together, blank"]
    keep = [three("now", h) for h in blank if three("now", h) > 0.005]
    print("low-income parents who lived together and left it blank:", len(blank), "| keep credits that the law doesn't allow:", len(keep), f"sum ${sum(keep):,.2f}, average ${sum(keep) / max(1, len(keep)):,.2f}, largest ${max(keep, default=0):,.2f}")
    show = lambda h: print(h["id"], h["year"], h["kind"], h["federal"], h["note"], json.dumps(h["people"][0]), "children", [p["age"] for p in h["people"] if p.get("child")], json.dumps(h["tu"]), json.dumps(h["new"]), *(f"{n} {val(n, h):.2f}" for n in TREES), f"law {h['law']:.2f}")
    gap = lambda n, h: abs(val(n, h) - h["law"])
    print("\nFURTHER FROM THE LAW at the new commit than on main (at most 80)")
    for h in sorted((h for h in every if gap("now", h) > gap("main", h) + 0.01), key=lambda h: -gap("now", h) + gap("main", h))[:80]: show(h)
    print("--\nWRONG IN BOTH (at most 12)")
    for h in sorted((h for h in every if not ok("main", h) and not ok("now", h)), key=lambda h: -gap("now", h))[:12]: show(h)
    print("--\nORDINARY homes that differ from the hand rule by more than a cent on main:", sum(gap("main", h) > 0.011 for h in every if h["kind"] in ("ordinary", "higher income") and h["year"] == 2025), "in 2025")
if not bad: report()
sys.stdout.flush()
def run(name, code, cases=None, tree=HEAD):
    global passed
    t = time.time(); done = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n" + code], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    tail = [x for x in done.stdout.splitlines() if re.search(r"\b\d+ (passed|failed|error)", x)][-1:] or [""]; n = int((re.search(r"(\d+) passed", tail[0]) or [0, 0])[1]); passed += n
    ok = done.returncode == 0 and (cases is None or n == cases)
    if not ok: bad.append(name)
    print(f"##### {'ok    ' if ok else 'FAILED'} {name}: exit {done.returncode}, {n} passed" + (f" of {cases}" if cases is not None else "") + f", {time.time() - t:.0f} s", flush=True)
    if not ok or not n: print(done.stdout[-5000:], flush=True)
for words in (["rules", "guard"], ["check-formulas"]):
    run("policyengine-core " + " ".join(words), f"from policyengine_core.scripts.policyengine_command import main\nsys.argv = ['policyengine-core', *{words!r}, '--base-ref', {git(HEAD, 'rev-parse', 'HEAD^1')!r}]\nsys.exit(main())")
import yaml
YAML = "import policyengine_us\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({tree!r}, p) for p in {paths!r}], {{'verbose': False}}))"
files = [f for f in (F / "tests-main.txt").read_text().split() if (pathlib.Path(HEAD) / f).exists()]
print("files or folders in the list:", len((F / "tests-main.txt").read_text().split()), "there:", len(files), flush=True)
run("California income tax, partner files, federal earned income credit", YAML.format(tree=HEAD, paths=[f for f in files if not f.endswith(".py")]))
run("Python tests", f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={HEAD}', *{[f for f in files if f.endswith('.py')]!r}]))")
groups = [x for x in (F / "groups.txt").read_text().splitlines() if x.strip()]
run(groups[0].split(":")[0], YAML.format(tree=HEAD, paths=groups[0].split(":")[1].split()))
class Plain(yaml.SafeDumper):
    def ignore_aliases(self, data): return True
CASE = re.compile(r"^- ", re.M); folder = pathlib.Path(HEAD) / "policyengine_us/tests/policy/zz_pieces"; folder.mkdir()
for p in (F / "tests.txt").read_text().split():
    q = pathlib.Path(HEAD) / p
    for f in sorted(q.rglob("*.yaml")) if q.is_dir() else [q]:
        text = f.read_text(); at = [m.start() for m in CASE.finditer(text)]; assert at, f
        for k in range(0, len(at), 16):
            piece = folder / f"{f.stem}_{k // 16 + 1}.yaml"; part = text[at[k]: at[k + 16] if k + 16 < len(at) else len(text)]
            if set(re.findall(r"(?m)(?:^|\s)\*(\w+)\s*$", part)) - set(re.findall(r"\s&(\w+)", part)):
                whole = yaml.load(text, Loader=yaml.CSafeLoader); assert len(whole) == len(at), f
                part = yaml.dump(whole[k:k + 16], Dumper=Plain, sort_keys=False, width=10_000); assert yaml.load(part, Loader=yaml.CSafeLoader) == whole[k:k + 16], f
            piece.write_text(part); run(f"{f.name}, cases {k + 1} to {min(k + 16, len(at))} of {len(at)}", YAML.format(tree=HEAD, paths=[str(piece.relative_to(HEAD))]), min(16, len(at) - k)); piece.unlink()
for line in groups[1:]: run(line.split(":")[0], YAML.format(tree=HEAD, paths=line.split(":")[1].split()))
print("TOTAL passed cases:", passed); print("SUMMARY:", f"FAILED: {bad}" if bad else "every step passed"); sys.exit(1 if bad else 0)
