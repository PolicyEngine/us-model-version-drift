"""On a GitHub runner: the rest of a change's test list on two versions of the core, in small groups, each in a process of its own."""
import os, pathlib, shutil, subprocess, sys, time

FIRST = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
SECOND = str(pathlib.Path(FIRST).parent / f"core-{os.environ['SECONDCORE']}")
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
uv = shutil.which("uv") or next((str(p) for r in (pathlib.Path.home() / ".local/bin", pathlib.Path.home() / ".cargo/bin", pathlib.Path("/opt/hostedtoolcache/uv")) if r.exists() for p in r.rglob("uv") if p.is_file()), None)
cores = [FIRST]
made = subprocess.run([uv or "uv", "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", SECOND, f"policyengine-core=={os.environ['SECONDCORE']}"], capture_output=True, text=True) if uv else None
if made is not None and not made.returncode:
    cores.append(SECOND)
else:
    print("second core not installed:", uv, made and made.stderr[-500:], flush=True)
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
GEORGIA = "policyengine_us/tests/policy/baseline/gov/states/ga/tax/income/credits/ga_low_income_credit.yaml"


def yaml_code(core, p):
    return f"""import os, sys
sys.path[:0] = [{core!r}, {TREE!r}]
os.chdir({TREE!r})
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, {p!r})], {{'verbose': False}}))"""


def georgia(where):
    for core in cores:
        done = subprocess.run([sys.executable, "-I", "-B", "-c", yaml_code(core, GEORGIA)], capture_output=True, text=True)
        lines = [line[:300] for line in done.stdout.splitlines() if " passed" in line or " failed" in line or line.startswith(("FAILED", "E  "))]
        print(f"Georgia's low income credit at {where}, core {core.rsplit('-', 1)[1]}: rc {done.returncode}", *lines[-14:], sep="\n   ", flush=True)


georgia("main")
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), "| commit", word("head"), "| main", word("base"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
contrib, python = (F / "contrib.txt").read_text().split(), (F / "python.txt").read_text().split()
health = [p for p in python if "/code_health/" in p]
other = [p for p in python if p not in health]
bad = []
georgia("the change")
for core in cores:
    name = core.rsplit("-", 1)[1]
    head = f"import os, sys\nsys.path[:0] = [{core!r}, {TREE!r}]\nos.chdir({TREE!r})\n"
    jobs = [([p], yaml_code(core, p)) for p in contrib]
    for group in [*([p] for p in other), health]:
        jobs.append((group, head + f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={TREE}', *{group!r}]))"))
    for group, code in jobs:
        start = time.time()
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
        lines = [line for line in done.stdout.splitlines() if " passed" in line or " failed" in line or line.startswith(("FAILED", "ERROR"))]
        print(f"core {name} rc {done.returncode} {time.time() - start:.0f} s {group[0].split('/tests/')[1]}{f' and {len(group) - 1} more' if len(group) > 1 else ''}: {' / '.join(lines[-6:])[:600]}", flush=True)
        if done.returncode:
            bad.append((name, group[0]))
            print(done.stdout[-1200:], done.stderr[-800:], flush=True)
print("SUMMARY: cores", [c.rsplit("-", 1)[1] for c in cores], "FAILED" if bad else "passed", bad)
sys.exit(1 if bad or len(cores) < 2 else 0)
