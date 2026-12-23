"""The repaired code: timing of two cases on both checkouts, SSI and state supplement YAML tests, then the slow long-term-care test files."""
import os, subprocess, sys, time
W = "/w/us-hub/fixes/deeming-speed-1221/ws"
S = f"{W}/out/scripts"
CORE = next(p for p in sys.path if "/runtime/core-" in p)
YAML = f"""
import os, sys
from policyengine_core.tools.test_runner import run_tests
import policyengine_us
from policyengine_us import CountryTaxBenefitSystem
assert policyengine_us.__file__.startswith({W + '/repo'!r})
system = CountryTaxBenefitSystem()
bad = 0
for folder in ({W + '/repo/policyengine_us/tests/policy/baseline/gov/ssa/ssi'!r}, {W + '/out/state-tests'!r}):
    paths = sorted(os.path.join(where, f) for where, _, files in os.walk(folder) for f in files if f.endswith('.yaml'))
    for start in range(0, len(paths), 12):
        code = int(run_tests(system, paths[start:start + 12], dict(verbose=False)) or 0)
        bad += bool(code)
        print('YAML', os.path.basename(folder), start, len(paths), 'files, code', code, flush=True)
print('YAML DONE, failing groups', bad, flush=True)
"""
def script(name):
    return f"import runpy; sys.argv=['{name}']; runpy.run_path({S + '/' + name!r}, run_name='__main__')"
STEPS = [
    ("breaks", script("steps.py"), {"STEPS": "breaks"}),
    ("timing", script("perf.py"), {"PERF_NAME": "perf-repair", "RUNS": "UT+VA/new/1;UT+VA/base/1;batch UT-VT-VA-WA-WV/new/1;batch UT-VT-VA-WA-WV/base/1"}),
    ("yaml", YAML, {}),
    ("slow files", script("regress_rest.py"), {"ONLY_FILES": open(f"{S}/repair_heavy.txt").read().strip(), "REST_NAME": "repair-heavy"}),
]
for name, body, extra in STEPS:
    start = time.time()
    run = subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys; sys.path[:0]=[{CORE!r},{W + '/repo'!r}]\n{body}"], env=dict(os.environ, **extra), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    print(f"=== {name}: rc {run.returncode}, {time.time() - start:.0f}s", flush=True)
    print(run.stdout[-40000:], flush=True)
print("REPAIR REST DONE", flush=True)
