"""On a GitHub runner: 900 made-up California homes at main, at the earlier commit and at the joined commit against a hand rule, then the reform files in pieces, the test folders of the programs that main changed, and the formula check."""
import json, os, pathlib, re, subprocess, sys, time
from collections import defaultdict
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"]); word = lambda n: (F / n).read_text().split()[0]
TREES = {"main": "/w/tree-main", "before": "/w/tree-before", "now": "/w/tree-now"}
def git(tree, *a): return subprocess.run(["git", "-C", tree, "-c", "user.name=t", "-c", "user.email=t@example.org", *a], check=True, capture_output=True, text=True).stdout.strip()
def fetch(tree, sha):
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(4):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(20)
    git(tree, "checkout", "-q", "FETCH_HEAD"); assert git(tree, "rev-parse", "HEAD") == sha
fetch(TREES["main"], word("base")); fetch(TREES["before"], word("before")); fetch(TREES["now"], word("base"))
git(TREES["now"], "apply", "--index", str(F / "change.patch")); same = git(TREES["now"], "write-tree") == word("tree.txt")
print("is the commit's tree:", same, "|", word("head"), "against", word("base"), "and", word("before"), flush=True)
if not same: sys.exit("another tree")
git(TREES["now"], "commit", "-q", "-m", "joined")
sys.path.insert(0, str(F)); sys.dont_write_bytecode = True
import homes as H
bad, passed, HEAD = [], 0, TREES["now"]
every = H.draw() + H.fixed()
for i, h in enumerate(every): h["id"] = i
json.dump(every, open("/w/homes.json", "w"))
started = {n: subprocess.Popen([sys.executable, "-I", "-B", str(F / "sim.py"), t, CORE, "/w/homes.json", f"/w/{n}.json", "no" if n == "main" else "yes"], stdout=open(f"/w/{n}.log", "w"), stderr=subprocess.STDOUT) for n, t in TREES.items()}
for n, p in started.items():
    if p.wait(): bad.append(f"count at {n}"); print(open(f"/w/{n}.log").read()[-3000:], flush=True)
def report():
    got = {n: json.load(open(f"/w/{n}.json")) for n in TREES}
    val = lambda n, h, how="together": got[n][how][str(h["id"])][h["read"]]
    for n in TREES:
        for how in got[n]:
            d = [(abs(val(n, h) - val(n, h, how)), h["id"]) for h in every if str(h["id"]) in got[n][how]]
            if how != "together" and d: print(f"{n}: {how}: {len(d)} homes, largest difference to the run together ${max(d)[0]:.4f} (home {max(d)[1]})")
    wrong = [(h["id"], h["federal"], got["now"]["together"][str(h["id"])]["filing_status"]) for h in every if h["federal"] != got["now"]["together"][str(h["id"])]["filing_status"]]
    print("homes whose federal status in the model isn't the intended one:", len(wrong), wrong[:10])
    print("\nFIXED HOMES: name | main | earlier commit | joined commit | by law")
    for h in every:
        if h["kind"] == "fixed": print(f"{'ok ' if abs(val('now', h) - h['law']) < 0.05 else '!! '}{h['name']} | {val('main', h):.2f} | {val('before', h):.2f} | {val('now', h):.2f} | {h['law']:.2f}")
    kinds = defaultdict(list)
    for h in every:
        if h["kind"] != "fixed": kinds[h["year"], h["kind"]].append(h)
    ok = lambda n, h: abs(val(n, h) - h["law"]) <= (0.05 if h["year"] == 2025 else 3)
    for a, b in (("main", "now"), ("main", "before"), ("before", "now")):
        print(f"\n{a} against {b}: year, kind: homes | right in both | wrong, then right | wrong in both | right, then wrong | moved | nearer (sum, largest) | further (sum, largest)")
        for k, hs in sorted(kinds.items()):
            c = defaultdict(int); near, far = [], []
            for h in hs:
                c[ok(a, h), ok(b, h)] += 1; x, z = abs(val(a, h) - h["law"]), abs(val(b, h) - h["law"])
                c["moved"] += abs(val(a, h) - val(b, h)) > 0.005
                if z < x - 0.01: near.append(x - z)
                if z > x + 0.01: far.append(z - x)
            print(k[0], k[1], len(hs), "|", c[True, True], "|", c[False, True], "|", c[False, False], "|", c[True, False], "|", c["moved"], "|", len(near), f"(${sum(near):,.2f}, ${max(near, default=0):,.2f}) |", len(far), f"(${sum(far):,.2f}, ${max(far, default=0):,.2f})")
    print("\nHOMES FURTHER FROM THE LAW at the joined commit than on main (at most 60), then wrong in both (at most 60)")
    show = lambda h: print(h["id"], h["year"], h["kind"], h["federal"], h["name"], json.dumps(h["people"][0]), "children", [p["age"] for p in h["people"] if p.get("child")], json.dumps(h["tu"]), json.dumps(h["new"]), f"main {val('main', h):.2f} before {val('before', h):.2f} now {val('now', h):.2f} law {h['law']:.2f}")
    drawn = [h for h in every if h["kind"] != "fixed"]; gap = lambda n, h: abs(val(n, h) - h["law"])
    for h in sorted((h for h in drawn if gap("now", h) > gap("main", h) + 0.01), key=lambda h: -gap("now", h))[:60]: show(h)
    print("--")
    for h in sorted((h for h in drawn if not ok("main", h) and not ok("now", h)), key=lambda h: -gap("now", h))[:60]: show(h)
if not bad:
    report()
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
for line in (F / "groups.txt").read_text().splitlines():
    if line.strip(): run(line.split(":")[0], YAML.format(tree=HEAD, paths=line.split(":")[1].split()))
class Plain(yaml.SafeDumper):
    def ignore_aliases(self, data): return True
CASE = re.compile(r"^- ", re.M); folder = pathlib.Path(HEAD) / "policyengine_us/tests/policy/zz_pieces"; folder.mkdir()
for p in (F / "tests.txt").read_text().split():
    q = pathlib.Path(HEAD) / p
    for f in sorted(q.rglob("*.yaml")) if q.is_dir() else [q]:
        text = f.read_text(); at = [m.start() for m in CASE.finditer(text)]; assert at, f
        for k in range(0, len(at), 8):
            piece = folder / f"{f.stem}_{k // 8 + 1}.yaml"; part = text[at[k]: at[k + 8] if k + 8 < len(at) else len(text)]
            if set(re.findall(r"(?m)(?:^|\s)\*(\w+)\s*$", part)) - set(re.findall(r"\s&(\w+)", part)):
                whole = yaml.load(text, Loader=yaml.CSafeLoader); assert len(whole) == len(at), f
                part = yaml.dump(whole[k:k + 8], Dumper=Plain, sort_keys=False, width=10_000); assert yaml.load(part, Loader=yaml.CSafeLoader) == whole[k:k + 8], f
            piece.write_text(part); run(f"{f.name}, cases {k + 1} to {min(k + 8, len(at))} of {len(at)}", YAML.format(tree=HEAD, paths=[str(piece.relative_to(HEAD))]), min(8, len(at) - k)); piece.unlink()
print("TOTAL passed cases:", passed); print("SUMMARY:", f"FAILED: {bad}" if bad else "every step passed"); sys.exit(1 if bad else 0)
