"""The helper by brute force, the lists it is given, the health test on broken trees, and each changed file put back."""
import re, shutil, sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from chk_lib import BASE, HERE, OUT, REPO, RULES, TMP, run_all, touched, with_change, worktree

worktree(BASE)
names = touched()
print(len(names), "files", flush=True)
code = [n for n in names if n.startswith("policyengine_us/variables/")]
HEALTH = "policyengine_us/tests/code_health/test_monthly_boolean_add.py"
yaml = [n for n in names if n.endswith(".yaml")]
jobs = [("helper", REPO, HERE / "chk_helper.py", [])]
(TMP / "names.txt").write_text("\n".join(names))
all_back = with_change(TMP / "chk-all-back")
for n in code:
    shutil.copy(BASE / n, all_back / n)
jobs.append(("health-on-main-code", all_back, HERE / "chk_tests.py", ["pytest", all_back / HEALTH]))
jobs.append(("health-new", REPO, HERE / "chk_tests.py", ["pytest", REPO / "policyengine_us/tests/code_health"]))
jobs.append(("new-yaml", REPO, HERE / "chk_tests.py", ["yaml", *[REPO / n for n in yaml]]))
one_back = with_change(TMP / "chk-one-back")
for n in code:
    shutil.copy(BASE / n, one_back / n)
jobs.append(("reverts", one_back, HERE / "chk_reverts.py", [TMP / "names.txt", REPO, BASE]))
codes = run_all(jobs, 3)
for name, *_ in jobs:
    text = (OUT / f"{name}.log").read_text(errors="replace")
    print("\n=====", name, codes[name], "\n" + (text[-9000:] if name in ("helper", "reverts") else text[-2500:]))
