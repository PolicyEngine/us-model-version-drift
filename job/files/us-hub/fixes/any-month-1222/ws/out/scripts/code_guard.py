"""What the new code-health test sees: main, the change, and each changed rule put back."""
import importlib.util, re, shutil, sys, time

from code_lib import BASE, HERE, REPO, TMP, changed

spec = importlib.util.spec_from_file_location("guard", REPO / "policyengine_us/tests/code_health/test_monthly_boolean_add.py")
guard = importlib.util.module_from_spec(spec)
start = time.time()
spec.loader.exec_module(guard)
print("loading the model:", round(time.time() - start), "s")
check = guard.test_yearly_add_does_not_read_monthly_boolean_stocks


def passes():
    try:
        check()
        return True, ""
    except AssertionError as error:
        return False, str(error)


start = time.time()
print("the change passes:", passes()[0], "scan", round(time.time() - start, 1), "s")
guard.REPO = BASE / "policyengine_us"
ok, message = passes()
print("main passes:", ok)
monthly = {n for n, v in guard.system.variables.items() if v.definition_period == guard.MONTH and v.value_type is bool}
deferred = {name for name, _ in guard.DEFERRED}
fake = TMP / "fake"
caught, missed = [], []
for path in changed():
    shutil.rmtree(fake, ignore_errors=True)
    (fake / "variables").mkdir(parents=True)
    for name in deferred:
        source = next((REPO / "policyengine_us/variables").rglob(f"{name}.py"))
        shutil.copy(source, fake / "variables")
    guard.REPO = fake
    assert passes()[0]
    shutil.copy(BASE / path, fake / "variables")
    (missed if passes()[0] else caught).append(path.rsplit("/", 1)[1][:-3])
print("put back one at a time, the test catches", len(caught), caught)
print("put back one at a time, the test misses", len(missed), missed)
one_line = re.compile(r"\badd\(\s*[\w.]+,\s*period,\s*[\[(]([^\])]*)[\])]")
for label, tree in (("main", BASE), ("change", REPO)):
    reads = set()
    for path in (tree / "policyengine_us/variables").rglob("*.py"):
        rule = guard.system.variables.get(path.stem)
        if rule is not None and rule.definition_period == guard.YEAR:
            for names in one_line.findall(path.read_text()):
                reads |= {(rule.name, n) for n in re.findall(r"[\"'](\w+)[\"']", names) if n in monthly}
    print("a one-line pattern on", label, "finds", len(reads), "extra to the list:", sorted(reads - guard.DEFERRED)[:40], "missing:", sorted(guard.DEFERRED - reads))
