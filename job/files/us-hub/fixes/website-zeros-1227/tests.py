"""Step 4: the test folders that use has_input_for_period, on main as it is and with the shared repair; which cases change, by name."""
import json, os, pathlib, re, subprocess, sys, time
TREE, F = sys.argv[1], sys.argv[2]
sys.path.insert(0, F)
import patch
CORE = next(p for p in sys.path if "/runtime/core-" in p)
SHARD, SHARDS = int(os.environ.get("SHARD", "0")), int(os.environ.get("SHARDS", "1"))
BASE = pathlib.Path(TREE) / "policyengine_us/tests/policy/baseline"
users = [l.split("policyengine_us/")[-1] for l in subprocess.run(["grep", "-rlF", "has_input_for_period", f"{TREE}/policyengine_us/variables"], capture_output=True, text=True).stdout.split()]
folders = set()
for u in users:
    rel = pathlib.Path(u).parent.relative_to("variables")
    while not (BASE / rel).is_dir():
        rel = rel.parent
    if len(rel.parts) >= 3:
        folders.add(BASE / rel)
yaml_files = sorted({f for d in folders for f in d.rglob("*.yaml")})
stems = {pathlib.Path(u).stem for u in users}
yaml_files = sorted(set(yaml_files) | {f for f in BASE.rglob("*.yaml") if f.stem in stems})
python_files = sorted(subprocess.run(["grep", "-rlE", "has_input_for_period|" + "|".join(sorted(stems - {"county"})), f"{TREE}/policyengine_us/tests", "--include=*.py"], capture_output=True, text=True).stdout.split())
mine, py = yaml_files[SHARD::SHARDS], python_files[SHARD::SHARDS]
print(len(users), "files use it;", len(yaml_files), "YAML files and", len(python_files), "Python test files in all;", len(mine), "and", len(py), "in this part", flush=True)
general = pathlib.Path(TREE) / "policyengine_us/tools/general.py"
clean = general.read_text()


def run(code):
    done = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n" + code], capture_output=True, text=True)
    return done.stdout + done.stderr


results = {}
for how in ("", "all", "plain"):
    general.write_text(clean); patch.apply(TREE, how)
    t = time.time(); failed, tail = set(), []
    for i in range(0, len(mine), 150):
        text = run(f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
run_tests(CountryTaxBenefitSystem(), {[str(f) for f in mine[i:i + 150]]!r}, {{'verbose': False}})""")
        failed |= {re.sub(r" - .*", "", l[7:]).split("baseline/")[-1] for l in text.splitlines() if l.startswith("FAILED ")} | {l for l in text.splitlines() if l.startswith("ERROR ")}
        tail.append(text.strip().splitlines()[-1][:200])
    if py:
        text = run(f"import pytest\npytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={TREE}', *{py!r}])")
        failed |= {re.sub(r" - .*", "", l[7:]) for l in text.splitlines() if l.startswith("FAILED ")} | {l[:200] for l in text.splitlines() if l.startswith("ERROR ")}
        tail.append("python: " + text.strip().splitlines()[-1][:200])
    results[how] = failed
    print(f"REPAIR {how or 'none'}: {len(failed)} failed, {time.time() - t:.0f} s; " + " | ".join(tail), flush=True)
    new = failed - results[""]
    for n in sorted(new)[:200]:
        print("  NEWLY FAILS:", n[:260], flush=True)
    for n in sorted(results[""] - failed)[:50]:
        print("  NEWLY PASSES:", n[:260], flush=True)
print("FAIL ON MAIN AS IT IS:", *sorted(results[""])[:40], sep="\n  ")
