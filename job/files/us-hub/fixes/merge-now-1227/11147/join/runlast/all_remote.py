"""On a GitHub runner: the named tests of a joined commit, one process per heavy file (a single process ran out of memory), the shared formula check, and childless California workers at the base and at the joined commit."""
import json, os, pathlib, re, subprocess, sys, time
import yaml

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, HEAD, BASE = pathlib.Path(os.environ["PROBEDIR"]), "/w/tree-head", "/w/tree-base"
word = lambda n: (F / n).read_text().split()[0]
def git(tree, *a): return subprocess.run(["git", "-C", tree, "-c", "user.name=t", "-c", "user.email=t@example.org", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", HEAD], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", HEAD, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(20)
git(HEAD, "checkout", "-q", "FETCH_HEAD"); git(HEAD, "worktree", "add", "-q", "--detach", BASE, "HEAD")
git(HEAD, "apply", "--index", str(F / "change.patch"))
same = git(HEAD, "write-tree") == word("tree.txt")
print("is the commit's tree:", same, flush=True)
if not same: sys.exit("another tree")
git(HEAD, "commit", "-q", "-m", "joined"); print("ran at", word("head"), "against", word("base"), flush=True)
results = []
def run(name, tree, code, cases=None):
    t = time.time()
    done = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n" + code], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    r, text = done.returncode, done.stdout
    tail = [x for x in text.splitlines() if re.search(r"\b\d+ (passed|failed|error)", x)][-1:] or [""]
    n = int((re.search(r"(\d+) passed", tail[0]) or [0, 0])[1])
    ok = r == 0 and (cases is None or n == cases)
    results.append((name, ok, n))
    print(f"##### {'ok    ' if ok else 'FAILED'} {name}: exit {r}, {n} passed" + (f" of {cases}" if cases is not None else "") + f", {time.time() - t:.0f} s", flush=True)
    if not ok or cases is None and "passed" not in tail[0]: print(text[-6000:], flush=True)
YAML = """import policyengine_us
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({tree!r}, p) for p in {paths!r}], {{'verbose': False}}))"""
class Plain(yaml.SafeDumper):  # writes every repeated block out, with no anchors
    def ignore_aliases(self, data): return True
CASE = re.compile(r"^- ", re.M)
tests = (F / "tests.txt").read_text().split()
heavy, light = [], []
for p in (t for t in tests if not t.endswith(".py")):
    (heavy if "/contrib/" in p else light).append(p)
folder = pathlib.Path(HEAD) / "policyengine_us/tests/policy/zz_pieces"; folder.mkdir()
run("YAML outside the reform folders", HEAD, YAML.format(tree=HEAD, paths=light))
for p in heavy:
    q = pathlib.Path(HEAD) / p
    for f in sorted(q.rglob("*.yaml")) if q.is_dir() else [q]:
        text = f.read_text(); at = [m.start() for m in CASE.finditer(text)]
        assert at, f
        for k in range(0, len(at), 8):
            piece = folder / f"{f.stem}_{k // 8 + 1}.yaml"
            part = text[at[k]: at[k + 8] if k + 8 < len(at) else len(text)]
            if set(re.findall(r"(?m)(?:^|\s)\*(\w+)\s*$", part)) - set(re.findall(r"\s&(\w+)", part)):  # an alias whose anchor stands in an earlier piece
                whole = yaml.load(text, Loader=yaml.CSafeLoader); assert len(whole) == len(at), f
                part = yaml.dump(whole[k:k + 8], Dumper=Plain, sort_keys=False, width=10_000)
                assert yaml.load(part, Loader=yaml.CSafeLoader) == whole[k:k + 8], f
            piece.write_text(part)
            run(f"{f.name}, cases {k + 1} to {min(k + 8, len(at))} of {len(at)}", HEAD, YAML.format(tree=HEAD, paths=[str(piece.relative_to(HEAD))]), min(8, len(at) - k)); piece.unlink()
probe = folder / "probe.yaml"; probe.write_text((F / "probe.yaml").read_text())
run("extra households", HEAD, YAML.format(tree=HEAD, paths=[str(probe.relative_to(HEAD))]), len(CASE.findall(probe.read_text())))
probe.unlink(); folder.rmdir()
PY = "import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={tree}', *{paths!r}]))"
py = [t for t in tests if t.endswith(".py")]
run("tests/code_health", HEAD, PY.format(tree=HEAD, paths=[p for p in py if "/code_health/" in p]))
for p in (p for p in py if "/code_health/" not in p):
    run(p.split("/tests/")[1], HEAD, PY.format(tree=HEAD, paths=[p]))
for words in (["rules", "guard"], ["check-formulas"]):
    run("policyengine-core " + " ".join(words), HEAD, f"from policyengine_core.scripts.policyengine_command import main\nsys.argv = ['policyengine-core', *{words!r}, '--base-ref', {git(HEAD, 'rev-parse', 'HEAD^1')!r}]\nsys.exit(main())")
SIM = """
import json
from policyengine_us import Simulation
out = {}
for status, people in (("SINGLE", ["a"]), ("JOINT", ["a", "b"])):
    p = {n: {"age": {2025: 40}} for n in people}
    s = Simulation(situation={"people": p, "tax_units": {"t": {"members": people}}, "spm_units": {"s": {"members": people}}, "families": {"f": {"members": people}},
        "marital_units": {"m": {"members": people}}, "households": {"h": {"members": people, "state_code": {2025: "CA"}}},
        "axes": [[{"name": "employment_income", "min": 0, "max": 1_000_000, "count": 2001, "period": 2025, "index": 0}]]})
    for v in ("ca_agi", "ca_deductions", "ca_exemptions", "ca_amt", "ca_income_tax", "household_net_income"):
        out[f"{status} {v}"] = [float(x) for x in s.calculate(v, 2025)]
json.dump(out, open(OUT, "w"))
"""
for n, t in (("base", BASE), ("head", HEAD)):
    run(f"childless workers at {n}", t, f"OUT = '/w/{n}.json'\n" + SIM)
try:
    a, b = (json.load(open(f"/w/{n}.json")) for n in ("base", "head"))
    for k in a:
        i = 120 if len(a[k]) == 2001 else 240 if len(a[k]) == 4002 else 0
        d = max(abs(x - y) for x, y in zip(a[k], b[k]))
        print(f"{k}: {len(a[k])} values, largest difference {d:.6f}; at $60,000 base {a[k][i]:.2f}, joined {b[k][i]:.2f}"); results.append((f"same as at the base: {k}", d <= 0.005 and len(a[k]) == len(b[k]), 0))
except OSError as gone:
    results.append((f"comparison: {gone}", False, 0))
bad = [n for n, ok, _ in results if not ok]
print("TOTAL passed cases:", sum(n for *_, n in results)); print("SUMMARY:", f"FAILED: {bad}" if bad else "every step passed"); sys.exit(1 if bad else 0)
