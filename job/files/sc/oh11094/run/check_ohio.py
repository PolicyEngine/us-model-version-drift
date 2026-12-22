"""Compare main with main plus the Ohio change, then run the test files on main plus the change."""
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
PATCH = HERE.parent / "against_main.patch"
MAIN = "cce03cfe954e9938c9bae455bfd7493f8cb54ab8"
T = pathlib.Path("/tmp/ohio")
T.mkdir(exist_ok=True)
CORE = [p for p in sys.path if "core-" in p][0]
FILE = "policyengine_us/tests/policy/baseline/gov/hhs/medicaid/eligibility/categories/medicaid_child_limit_with_other_coverage.yaml"
CATS = "policyengine_us/parameters/gov/hhs/medicaid/eligibility/categories"


def sh(*c, **k):
    return subprocess.run([str(x) for x in c], capture_output=True, text=True, **k)


main, new = T / "main", T / "new"
main.mkdir()
for c in (["init", "-q"], ["fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", MAIN], ["checkout", "-q", "FETCH_HEAD"]):
    done = sh("git", "-C", main, *c)
    assert done.returncode == 0, done.stderr
shutil.copytree(main, new, symlinks=True)
done = sh("git", "-C", new, "apply", "--3way", "--whitespace=nowarn", PATCH)
print("patch applies to main", MAIN[:11], "rc", done.returncode, done.stderr[-600:])
print(sh("git", "-C", new, "status", "--short").stdout)
sh("git", "-C", new, "-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-aqm", "change")
print(sh("git", "-C", new, "show", "--stat", "--format=%h", "HEAD").stdout, flush=True)


def env(root):
    return dict(os.environ, PYTHONPATH=os.pathsep.join([CORE, str(root)]))


def start(root, name, *c):
    log = open(T / f"{name}.log", "w")
    return subprocess.Popen([str(x) for x in c], env=env(root), cwd="/tmp", stdout=log, stderr=subprocess.STDOUT)


YAML = ("import sys; from policyengine_core.tools.test_runner import run_tests; from policyengine_us import CountryTaxBenefitSystem; "
        "import policyengine_us; print(policyengine_us.__file__); sys.exit(run_tests(CountryTaxBenefitSystem(), sys.argv[1:], {'verbose': False}))")

runs = [start(r, f"measure-{r.name}", sys.executable, HERE / "measure_ohio.py", r, T / f"{r.name}.json") for r in (main, new)]
for r in runs:
    r.wait()
(HERE / "out").mkdir(exist_ok=True)
for r in (main, new):
    if (T / f"{r.name}.json").exists():
        shutil.copy(T / f"{r.name}.json", HERE / "out")
for r in (main, new):
    print((T / f"measure-{r.name}.log").read_text()[-1200:], flush=True)

a, b = (json.load(open(T / f"{n}.json")) for n in ("main", "new"))
print("\n== ceilings, 2026: highest whole monthly dollar that qualifies [ages 0, 3, 10]")
for label, data in (("main", a), ("new", b)):
    for cov, tier in (("has_esi", "insured"), ("None", "uninsured"), ("has_esi", "uninsured")):
        print(label, cov, tier, {s: [data["ceilings"].get(f"{cov}|{tier}|{s}|{g}") for g in (0, 3, 10)] for s in range(1, 13)})
print("\n== sweep")
for k in a["sweep"]:
    x, y = a["sweep"][k], b["sweep"][k]
    if x.startswith("ERROR") or y.startswith("ERROR"):
        print(k, "main:", x[:200], "| new:", y[:200])
        continue
    moved = [(g, i, j) for g, i, j in zip(a["grid"], x, y) if i != j]
    print(k, "people", len(x), "moved", len(moved), "states", sorted({g[0] for g, *_ in moved}), "ages", sorted({int(g[1]) for g, *_ in moved}),
          "sources", sorted({g[2] for g, *_ in moved}), "levels", sorted({g[3] for g, *_ in moved}), "gained", sum(j == "1" for *_, j in moved))
    if "eligible" in k:
        oh = {}
        for g, j in zip(b["grid"], y):
            if g[0] == "OH" and g[1] in ("5", "18", "19") and j == "1":
                oh.setdefault((g[1], g[2]), []).append(g[3])
        print("   OH new, eligible levels:", {f"{p[0]} {p[1][:22]}": v for p, v in oh.items()})
print("\n== households: every variable that moves")
print("variables that fail in both", len(a["errors"]), list(a["errors"].items())[:4])
print("fail in one only", set(a["errors"]) ^ set(b["errors"]))
for name in a["households"]:
    print("--", name, a["order"][name])
    for v, x in a["households"][name].items():
        y = b["households"][name].get(v)
        if x != y:
            print("    ", v, x, "->", y)
    keep = ("is_medicaid_eligible", "medicaid", "wic", "aca_ptc", "lifeline", "is_aca_ptc_eligible", "household_net_income")
    print("   new:", {v: b["households"][name].get(v) for v in keep}, flush=True)

print("\n== the changed test file on main's code")
shutil.copy(new / FILE, main / FILE)
start(main, "oldcode", sys.executable, "-c", YAML, main / FILE).wait()
print("\n".join(l for l in (T / "oldcode.log").read_text().splitlines() if re.search(r"FAILED|passed|failed|Error|differs", l))[:6000], flush=True)

for value in ("1.60", "1.62"):
    tree = T / f"v{value}"
    tree.mkdir()
    shutil.copytree(new / "policyengine_us", tree / "policyengine_us", ignore=shutil.ignore_patterns("tests"))
    (tree / FILE).parent.mkdir(parents=True)
    shutil.copy(new / FILE, tree / FILE)
    for age in ("infant", "young_child", "older_child"):
        f = tree / CATS / age / "income_limit_with_other_coverage.yaml"
        text = f.read_text()
        assert text.count("2014-01-01: 1.61\n") == 1
        f.write_text(text.replace("2014-01-01: 1.61\n", f"2014-01-01: {value}\n"))
    start(tree, f"v{value}", sys.executable, "-c", YAML, tree / FILE).wait()
    print("\n== Ohio at", value)
    print("\n".join(l for l in (T / f"v{value}.log").read_text().splitlines() if re.search(r"^FAILED|passed|failed|Error", l))[:3000], flush=True)

print("\n== test folders on main plus the change")
BASE = new / "policyengine_us/tests/policy/baseline"
ok = True
for folder in ("gov/hhs/medicaid/eligibility", "gov/hhs/medicaid/income", "gov/hhs/medicaid/costs", "gov/hhs/chip", "gov/usda/wic", "gov/aca", "gov/fcc", "gov/states/oh"):
    if not (BASE / folder).exists():
        print(folder, "missing")
        continue
    n = folder.replace("/", "-")
    rc = start(new, n, sys.executable, "-c", YAML, BASE / folder).wait()
    text = (T / f"{n}.log").read_text()
    print(folder, "rc", rc, [l for l in text.splitlines() if re.search(r"\d+ (passed|failed)", l)][-1:] or text[-500:], flush=True)
    print("\n".join(l for l in text.splitlines() if l.startswith("FAILED"))[:1500])
rc = start(new, "health", sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--rootdir={new}", new / "policyengine_us/tests/code_health").wait()
print("code_health rc", rc, (T / "health.log").read_text()[-700:])
