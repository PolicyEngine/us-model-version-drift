"""One process: the YAML folders and Python tests the change could affect, one unit at a time. Resumable."""
import contextlib, gc, io, json, os, re, sys, time
W = "/w/us-hub/fixes/deeming-speed-1221/ws"
REPO = f"{W}/repo"
DONE = f"{W}/out/regress.json"
B = "policyengine_us/tests/policy/baseline/gov"
FOLDERS = [f"{B}/ssa/ssi", f"{B}/hhs/medicaid", f"{B}/states/nh", f"{B}/states/ok", f"{B}/states/ca/cdss/capi"]
import pytest
import policyengine_us
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
assert policyengine_us.__file__.startswith(REPO)
sys.path.insert(0, f"{W}/out/scripts")
import stamp
stamp.check("regress.json")
units = []
for folder in FOLDERS:
    for where, _, files in sorted(os.walk(f"{REPO}/{folder}")):
        paths = [os.path.join(where, f) for f in sorted(files) if f.endswith(".yaml")]
        for start in range(0, len(paths), 12):
            units.append((f"yaml {os.path.relpath(where, REPO + '/' + B)} {start}", paths[start:start + 12]))
# The supplement tests of the states whose formulas changed, and Colorado's and Missouri's, copied from the commit: the sparse checkout leaves them out.
for where, _, files in sorted(os.walk(f"{W}/out/state-tests")):
    paths = [os.path.join(where, f) for f in sorted(files) if f.endswith(".yaml")]
    if paths:
        units.append((f"yaml copied {os.path.relpath(where, W + '/out/state-tests')}", paths))
core = f"{REPO}/policyengine_us/tests/core"
for name in sorted(os.listdir(core)):
    if name.startswith("test_") and name.endswith(".py") and re.search("ssi|deem|medicaid|parent|spouse", name):
        units.append((f"py {name}", [f"{core}/{name}"]))
# Checks on every variable, formula branch or Medicaid parent link, beyond the names the brief gives.
for name in ("core/test_input_variable_definitions", "core/test_org_input_variables", "core/test_override_branches",
             "core/test_temporary_comparison_branches", "core/test_unkept_temporary_branches", "core/test_abolition_periods",
             "test_formulas_do_not_write_into_cached_arrays", "test_ny_medicaid_young_adult_parent_links", "test_medicaid_federal_share_invariants"):
    units.append((f"py extra {name}", [f"{REPO}/policyengine_us/tests/{name}.py"]))
# States whose formulas changed first, then the rest in order.
units.sort(key=lambda unit: not unit[0].startswith("yaml copied"))
stop = time.time() + float(os.environ.get("MINUTES", "100")) * 60
done = json.load(open(DONE)) if os.path.exists(DONE) else {}
system = None
for name, paths in units:
    if name in done and not done[name]["code"]:
        continue
    if time.time() > stop:
        break
    start = time.time()
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        if name.startswith("yaml"):
            system = system or CountryTaxBenefitSystem()
            code = run_tests(system, paths, {"verbose": False})
        else:
            code = pytest.main(["-q", "-p", "no:cacheprovider", f"--rootdir={REPO}", *paths])
    text = out.getvalue()
    summary = re.findall(r"(?:^|\s)((?:\d+ (?:passed|failed|skipped|error|errors|xfailed|warnings?|deselected)(?:, )?)+)", text)
    done[name] = dict(code=int(code or 0), summary=summary[-1:] or [text[-300:]], seconds=round(time.time() - start), files=len(paths))
    json.dump(done, open(DONE, "w"), indent=1)
    print(name, len(paths), "files", done[name]["code"], done[name]["summary"], f"{time.time()-start:.0f}s", flush=True)
    if code:
        print(text[-3500:], flush=True)
    gc.collect()
bad = [n for n, d in done.items() if d["code"]]
print("ALL UNITS DONE" if len(done) == len(units) else "UNFINISHED", len(done), "of", len(units), "failing", bad, flush=True)
