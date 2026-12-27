"""On a GitHub runner: the commit's test files in several processes, because one process with all of them runs out of memory."""
import os, pathlib, re, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
D, T = pathlib.Path(os.environ["COUNTDIR"]), "/w/change-tree"
word = lambda n: (D / ".." / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", T, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", T], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", T, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
git("apply", "--index", str(D / "../change.patch"))
have = git("write-tree")
print("commit", word("head"), "| the tree is the commit's:", have == word("tree.txt"), "| core", CORE.rsplit("-", 1)[1], flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
files = [f for f in (D / "../tests.txt").read_text().split() if (pathlib.Path(T) / f).exists()]
print(len(files), "files or folders", flush=True)
B = "policyengine_us/tests/policy/"
groups = {"education": "baseline/gov/ed", "broadband": "baseline/gov/fcc", "federal tax": "baseline/gov/irs", "states": "baseline/gov/states", "household": "baseline/household", "partners": "baseline/partners", "reforms": "contrib/congress", "reform lists": "reform/"}
batches = {name: [f for f in files if not f.endswith(".py") and f.startswith(B + start)] for name, start in groups.items()}
for path in sorted((pathlib.Path(T) / B / "contrib/cbo/itemized_deduction_value_cap").glob("*.yaml")):
    batches[path.stem] = [str(path.relative_to(T))]
python = [f for f in files if f.endswith(".py")]
health = [f for f in python if "/code_health/" in f]
rest = [f for f in python if f not in health]
batches["python, code health"] = health
for k in range(0, len(rest), 4):
    batches[f"python, {k // 4 + 1}"] = rest[k : k + 4]
listed = {f for b in batches.values() for f in b}
print("not in a batch:", [f for f in files if f not in listed], flush=True)
bad, total = [], {"YAML": 0, "Python": 0}
for name, names in batches.items():
    if not names:
        continue
    start = f"import os, sys\nsys.path[:0] = [{CORE!r}, {T!r}]\nos.chdir({T!r})\n"
    if name.startswith("python"):
        code = start + f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={T}', *{names!r}]))"
    else:
        code = start + f"""import policyengine_us
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({T!r}, p) for p in {names!r}], {{'verbose': False}}))"""
    t = time.time()
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    text = done.stdout + done.stderr
    last = [l for l in text.splitlines() if re.search(r"\d+ (passed|failed|error)", l)][-1:]
    kind = "Python" if name.startswith("python") else "YAML"
    total[kind] += int((re.search(r"(\d+) passed", " ".join(last)) or [0, 0])[1])
    print(f"{name}: rc {done.returncode}, {round(time.time() - t)} s, {last}", flush=True)
    if done.returncode:
        bad.append(name)
        print("\n".join(l[:300] for l in text.splitlines()[-60:]), flush=True)
if CORE.endswith("3.50.1"):
    # The changed test files on main and on the commit before: the new cases have to fail there.
    changed = [l for l in git("diff", "--cached", "--name-only", "HEAD").splitlines() if "/tests/" in l]
    changed += [f for f in (D / "changed.txt").read_text().split() if f not in changed]
    for name, sha in (("main", "9f5549229f935a41f765af9a9b60c86d54e94508"), ("the commit before", word("base"))):
        old = f"/w/old-{sha[:8]}"
        subprocess.run(["git", "init", "-q", old], check=True)
        subprocess.run(["git", "-C", old, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha], check=True)
        subprocess.run(["git", "-C", old, "checkout", "-q", "FETCH_HEAD"], check=True)
        for f in changed:
            (pathlib.Path(old) / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(f"{T}/{f}", f"{old}/{f}")
        code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {old!r}]
os.chdir({old!r})
import policyengine_us
assert policyengine_us.__file__.startswith({old!r})
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({old!r}, p) for p in {changed!r}], {{'verbose': False}}))"""
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
        text = done.stdout + done.stderr
        print(f"changed test files on {name}:", [l for l in text.splitlines() if re.search(r"\d+ (passed|failed)", l)][-1:], flush=True)
        print("\n".join(sorted({l[:250] for l in text.splitlines() if l.startswith("FAILED")})), flush=True)
print("SUMMARY passed:", total, "| failed batches:", bad)
sys.exit(1 if bad else 0)
