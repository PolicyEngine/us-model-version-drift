"""On a GitHub runner: groups.txt of the named folder, one test process for each line, then core's formula check and rules guard against the base commit."""
import os, pathlib, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
print("ran at head", word("head"), flush=True)
git("-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "change")
run = lambda code: subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n" + code]).returncode
probe = pathlib.Path(TREE) / "policyengine_us/tests/policy/probe.yaml"
bad = []
for line in (F / "tests.txt").read_text().splitlines():
    files = line.split()
    if not files:
        continue
    if files == ["PROBE"]:
        shutil.copy(F / "probe.yaml", probe)
        files = [str(probe.relative_to(TREE))]
    missing = [f for f in files if not (pathlib.Path(TREE) / f).exists()]
    if missing:
        bad.append("missing " + " ".join(missing))
        continue
    started = time.time()
    if files[0].endswith(".py"):
        rc = run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={TREE}', *{files!r}]))")
    else:
        rc = run(f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, p) for p in {files!r}], {{'verbose': False}}))""")
    print(f"##### GROUP {files[0]} (+{len(files) - 1}) rc {rc}, {time.time() - started:.0f} s", flush=True)
    if probe.exists():
        probe.unlink()
    if rc:
        bad.append(files[0])
for command in (["check-formulas"], ["rules", "guard"]):
    code = f"""from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', *{command!r}, '--base-ref', {word("base")!r}]
sys.exit(entry.load()())"""
    print("#####", " ".join(command), flush=True)
    rc = run(code)
    print("##### rc", rc, flush=True)
    if rc:
        bad.append(command[0])
print("SUMMARY:", "FAILED " + " | ".join(bad) if bad else "every group and both checks passed")
sys.exit(1 if bad else 0)
