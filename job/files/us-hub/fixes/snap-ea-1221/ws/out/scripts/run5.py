"""Run the two changed test files, the seven SNAP subfolder files that name SNAP totals, and the unemployment file, one at a time."""
import contextlib, gc, io, json, re, subprocess, os, sys, time

start = time.time()
ws = "/w/us-hub/fixes/snap-ea-1221/ws"
record = f"{ws}/out/file_results.jsonl"
core = re.search(r"core-([\d.]+)", sys.path[0] + sys.path[1])[1]
S = f"{ws}/repo/policyengine_us/tests/policy/baseline/gov/usda/snap"
FILES = [
    "snap_emergency_allotment",
    "snap_min_allotment",
    "income/snap_unearned_income_state_ssi_supplements",
    "income/deductions/heat_and_eat/snap",
    "eligibility/work_requirements/snap_work_requirement_disqualification_income_treatment",
    "income/ineligible_members/integration",
    "income/deductions/snap_individual_utility_allowance",
    "income/deductions/snap_standard_utility_allowance",
    "eligibility/work_requirements/is_snap_abawd_exempt",
    "eligibility/work_requirements/is_receiving_unemployment_compensation",
]
rows = [json.loads(line) for line in open(record)]
done = {(r["file"], r.get("core", "3.49.37")) for r in rows}

import policyengine_core
import policyengine_us
from policyengine_us import CountryTaxBenefitSystem
from policyengine_core.tools import test_runner
from policyengine_core.tools.test_runner import run_tests

print("core", core, policyengine_core.__file__, policyengine_us.__file__, flush=True)
assert f"core-{core}/" in policyengine_core.__file__ and policyengine_us.__file__.startswith(f"{ws}/repo/")
system = CountryTaxBenefitSystem()
print(f"ready after {time.time() - start:.0f} s", flush=True)
for name in FILES:
    f = f"{S}/{name}.yaml"
    if (f, core) in done:
        continue
    test_runner._tax_benefit_system_cache.clear()
    gc.collect()
    rss = int(subprocess.run(["ps", "-o", "rss=", "-p", str(os.getpid())], capture_output=True, text=True).stdout) / 1e6
    if time.time() - start > 1650 or rss > 4.5:
        print(f"stopped before {name}: {time.time() - start:.0f} s, {rss:.1f} GB")
        break
    t, out = time.time(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        rc = int(run_tests(system, [f], {"verbose": False}))
    text = out.getvalue()
    row = {"file": f, "core": core, "rc": rc, "summary": text.strip().splitlines()[-1].strip("= "), "seconds": round(time.time() - t)}
    row["fails"] = re.findall(r"Test '(.+?)':\n\s+(.+)", text) if rc else []
    if rc:
        row["text"] = text[-6000:]
    with open(record, "a") as handle:
        handle.write(json.dumps(row) + "\n")
    print(rc, row["summary"], name, f"{rss:.1f} GB before", row["fails"][:3], re.findall(r"^E\s+(.+)", text, re.M)[:4] if rc else "", flush=True)
else:
    print("ALL DONE")
