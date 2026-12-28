"""ok_cover.py <core folder> <tree> <base commit> <coverage folder>: which changed lines of the variables do Oklahoma's supplement folder and the SSI eligibility folder reach? Branches count, as in the repository's own check."""
import json
import os
import re
import subprocess
import sys

core, tree, base, extra = sys.argv[1:5]
sys.path[:0] = [core, tree]
sys.path.append(extra)
os.chdir(tree)
import coverage  # noqa: E402

git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout  # noqa: E731
files = [f for f in git("diff", "--name-only", "--diff-filter=d", base, "HEAD").split() if "/variables/" in f and f.endswith(".py")]
cov = coverage.Coverage(branch=True, include=[f"{tree}/{f}" for f in files], data_file="/w/count/cov.data", config_file=False)
cov.start()
from policyengine_core.tools.test_runner import run_tests  # noqa: E402

from policyengine_us import CountryTaxBenefitSystem  # noqa: E402

T = "policyengine_us/tests/policy/baseline/gov/"
rc = run_tests(CountryTaxBenefitSystem(), [f"{tree}/{T}states/ok/dhs/ssp", f"{tree}/{T}ssa/ssi/eligibility/income/deemed"], {"verbose": False})
cov.stop()
cov.json_report(outfile="/w/count/cov.json")
found = json.load(open("/w/count/cov.json"))["files"]
found = {os.path.relpath(k, tree) if os.path.isabs(k) else k: v for k, v in found.items()}
print("coverage", coverage.__version__, "tests rc", int(rc))
lines = hit = 0
for f in files:
    changed = set()
    for start, size in re.findall(r"(?m)^@@ -\S+ \+(\d+)(?:,(\d+))? @@", git("diff", "-U0", base, "HEAD", "--", f)):
        changed |= set(range(int(start), int(start) + int(size or 1)))
    if f not in found:
        print("NOT MEASURED", f)
        lines += 1
        continue
    v = found[f]
    half = {a for a, _ in v["missing_branches"]}
    counted = changed & (set(v["executed_lines"]) | set(v["missing_lines"]))
    bad = sorted(n for n in counted if n in v["missing_lines"] or n in half)
    lines, hit = lines + len(counted), hit + len(counted) - len(bad)
    print(f"{f.split('/')[-1]}: {len(counted) - len(bad)} of {len(counted)} changed lines reached; not or half reached: {bad}; whole file, missing {v['missing_lines']}, half {sorted(half)}")
print(f"PATCH COVERAGE {hit} of {lines}")
sys.exit(0 if hit == lines and not int(rc) else 1)
