"""Each changed file put back to main, one at a time, in a tree of its own: does the health check name it, and does a YAML case fail?"""
import importlib.util, pathlib, shutil, subprocess, sys

listed, repo, base = pathlib.Path(sys.argv[1]).read_text().split(), pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
here = pathlib.Path.cwd()  # a tree whose code is main and whose tests are new
import policyengine_us

print(policyengine_us.__file__)
code = [n for n in listed if n.startswith("policyengine_us/variables/")]
yaml = [str(here / n) for n in listed if n.endswith(".yaml")]
spec = importlib.util.spec_from_file_location("health", here / "policyengine_us/tests/code_health/test_monthly_boolean_add.py")
for n in code:
    shutil.copy(repo / n, here / n)
health = importlib.util.module_from_spec(spec)
spec.loader.exec_module(health)
known = set().union(*health.KNOWN.values())
reads = sorted(health.yearly_reads())
print("with the change: new", set(reads) - known, "gone", known - set(reads), "repeats", len(reads) - len(set(reads)))
for n in code:
    shutil.copy(base / n, here / n)
    found = set(health.yearly_reads()) - known
    print("health |", pathlib.Path(n).stem, "|", sorted(found) or "not named", flush=True)
    shutil.copy(repo / n, here / n)
# YAML: the files whose lists come from parameters or whose months are named, put back one at a time.
from chk_lib import OUT, child

for n in code:
    shutil.copy(base / n, here / n)
    log = OUT / f"yaml-back-{pathlib.Path(n).stem}.log"
    rc = child(here, pathlib.Path(__file__).with_name("chk_tests.py"), "yaml", *yaml, log=log).wait()
    failed = [line[:150] for line in log.read_text(errors="replace").splitlines() if line.startswith(("FAILED", "ERROR")) or " passed" in line]
    print("yaml |", pathlib.Path(n).stem, "| exit", rc, failed[:5], flush=True)
    shutil.copy(repo / n, here / n)
