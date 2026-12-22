"""Existing and new tests of the change, on main and on the change, plus the reads, probes and code-health checks."""
import os, pathlib, shutil, subprocess, sys, time

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from code_lib import BASE, CORE, HERE, OUT, REPO, TMP, changed, child, git, main_tree

main_tree()
OUT.mkdir(parents=True, exist_ok=True)
rules = [p.rsplit("/", 1)[1][:-3] for p in changed()]
tests = REPO / "policyengine_us/tests"
yaml = sorted(set(git("grep", "-lwE", "(" + "|".join(rules) + ")", "--", "policyengine_us/tests/*.yaml").split()))
new_yaml = [n for n in git("diff", "--name-only", "HEAD").split() if n.endswith(".yaml")]
yaml = sorted(set(yaml) | set(new_yaml))
python = git("grep", "-lwE", "(" + "|".join(rules) + "|any_month|va_eap_income_test)", "--", "policyengine_us/tests/*.py").split()
python = [p for p in python if "/code_health/" not in p]
print(len(rules), "rules,", len(yaml), "YAML files,", len(python), "Python files", python, flush=True)

runner = TMP / "yaml_run.py"
runner.write_text("import sys\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\n"
                  "sys.exit(run_tests(CountryTaxBenefitSystem(), sys.argv[1:], {'verbose': False}))\n")
pyrun = TMP / "py_run.py"
pyrun.write_text("import sys, gc, pytest\nimport policyengine_us\ngc.collect(); gc.freeze()\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--durations=5', *sys.argv[1:]]))\n")
jobs = []
for k in range(8):
    jobs.append((f"yaml-new-{k}", REPO, runner, [REPO / p for p in yaml[k::8]]))
copies = TMP / "new-yaml"
copies.mkdir()
for p in new_yaml:
    shutil.copy(REPO / p, copies)
jobs.append(("newyaml-on-main", BASE, runner, sorted(copies.glob("*.yaml"))))
jobs.append(("py-new", REPO, pyrun, [f"--rootdir={REPO}", *[REPO / p for p in python]]))
jobs.append(("fcc-on-main", BASE, pyrun, [f"--rootdir={BASE}", BASE / "policyengine_us/tests/policy/baseline/gov/fcc/test_vectorization.py"]))
jobs.append(("health-new", REPO, pyrun, [f"--rootdir={REPO}", tests / "code_health"]))
jobs.append(("guard", REPO, HERE / "code_guard.py", []))
for label, tree in (("main", BASE), ("new", REPO)):
    jobs.append((f"probe-{label}", tree, HERE / "code_probe.py", [label]))
    for year in (2023, 2026):
        jobs.append((f"reads-{label}-{year}", tree, HERE / "code_reads.py", [label, ",".join(rules), year]))
running, waiting, codes = [], list(jobs), {}
while running or waiting:
    while waiting and len(running) < 3:
        name, tree, script, args = waiting.pop(0)
        running.append((child(tree, script, *args, log=OUT / f"{name}.log"), name, time.time()))
    for item in [r for r in running if r[0].poll() is not None]:
        codes[item[1]] = (item[0].returncode, round(time.time() - item[2]))
        running.remove(item)
        print(item[1], "exit", item[0].returncode, codes[item[1]][1], "s", flush=True)
    time.sleep(1)
for name, *_ in jobs:
    text = (OUT / f"{name}.log").read_text(errors="replace")
    print(f"\n===== {name} {codes[name]}\n" + text[-1500:])
ruff = [p for p in git("diff", "--name-only", "HEAD").split() if p.endswith(".py")] + ["policyengine_us/tests/code_health/test_monthly_boolean_add.py"]
for command in (["format", "--check"], ["check"]):
    done = subprocess.run([str(pathlib.Path(sys.executable).parent / "ruff"), *command, *ruff], cwd=REPO, capture_output=True, text=True)
    print("ruff", *command, done.returncode, (done.stdout + done.stderr)[-300:])
