"""On a GitHub runner: core's formula check and rules guard against the base commit, then the named YAML files in parts of four cases, each part in a process of its own, two at a time. A folder runs whole."""
import concurrent.futures, os, pathlib, re, subprocess, sys, time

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
print("ran at", word("head"), flush=True)
git("-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "change")
HEAD = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n"
bad = []
for command in (["check-formulas"], ["rules", "guard"]):
    code = HEAD + f"""from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', *{command!r}, '--base-ref', {word('base')!r}]
sys.exit(entry.load()())"""
    result = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    print("#####", " ".join(command), "rc", result.returncode)
    print((result.stdout + result.stderr)[-3000:], flush=True)
    if result.returncode:
        bad.append(command[0])
sys.path[:0] = [CORE]
import yaml

parts = pathlib.Path("/w/parts")
parts.mkdir()
jobs = []
for f in (F / "tests.txt").read_text().split():
    p = pathlib.Path(TREE) / f
    if p.is_dir():
        jobs.append((f, None, str(p)))
        continue
    cases = yaml.safe_load(p.read_text())
    for i in range(0, len(cases), 4):
        q = parts / f"{p.stem}_{i // 4 + 1}.yaml"
        q.write_text(yaml.safe_dump(cases[i : i + 4], sort_keys=False, allow_unicode=True))
        jobs.append((f"{p.name} {i + 1}-{min(i + 4, len(cases))}", len(cases[i : i + 4]), str(q)))


def job(j):
    name, count, path = j
    code = HEAD + f"""import policyengine_us, policyengine_core
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{path!r}], {{'verbose': False}}))"""
    t = time.time()
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    out = r.stdout + r.stderr
    m = re.search(r"(\d+) passed", out)
    passed = int(m[1]) if m else 0
    ok = r.returncode == 0 and passed and (count is None or passed == count)
    print(f"##### {name}: rc {r.returncode}, {passed} passed of {count or 'all'}, {time.time() - t:.0f} s", flush=True)
    if not ok:
        print(out[-5000:], flush=True)
    return ok, passed


with concurrent.futures.ThreadPoolExecutor(2) as pool:
    done = list(pool.map(job, jobs))
failed = [j[0] for j, d in zip(jobs, done) if not d[0]]
print("CHECKS SUMMARY:", "FAILED " + " ".join(bad) if bad else "both checks passed", "| YAML SUMMARY:", sum(d[1] for d in done), "passed,", "FAILED " + "; ".join(failed) if failed else "no failure")
sys.exit(1 if bad or failed else 0)
