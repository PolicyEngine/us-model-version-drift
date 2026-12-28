"""On a GitHub runner: the named tests in fresh processes, core's formula check and rules guard, then the reading's homes on main, before the repairs and now."""
import json, os, pathlib, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, "-c", "user.name=check", "-c", "user.email=check@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD"); main = git("rev-parse", "HEAD")
def take(patch, tree):
    git("checkout", "-q", "-f", main); git("apply", "--index", str(F / patch)); have = git("write-tree")
    print("tree", have, "is the commit's tree:", have == word(tree), flush=True); assert have == word(tree)
    git("commit", "-q", "--no-verify", "-m", "change"); return git("rev-parse", "HEAD")
before = take("joined.patch", "joined_tree.txt"); now = take("change.patch", "tree.txt")
print("ran at", word("head"), "on main", word("base"), flush=True)
child = lambda code: subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n" + code], capture_output=True, text=True)
ends = {}
def yaml(name, files):
    missing = [f for f in files if not (pathlib.Path(TREE) / f).exists()]
    t = time.time(); r = child(f"""import policyengine_us, policyengine_core
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, p) for p in {files!r}], {{'verbose': False}}))""")
    ends["yaml " + name] = r.returncode or len(missing)
    lines = (r.stdout + r.stderr).splitlines()
    bad = [l for l in lines if l.startswith(("FAILED", "ERROR", "E  "))]
    print(f"##### yaml {name}: rc {r.returncode}, {time.time() - t:.0f} s, missing {missing}, last line: {([l for l in lines if ' passed' in l or ' failed' in l] or lines[-3:])[-1]}")
    if r.returncode:
        print("\n".join(bad[:40]) or "\n".join(lines[-60:]))
    sys.stdout.flush()
groups = json.loads((F / "groups.json").read_text())
with ThreadPoolExecutor(2) as pool:
    list(pool.map(lambda g: yaml(*g), groups["yaml"]))
if groups["python"]:
    r = child(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={TREE}', *{groups['python']!r}]))"); ends["python"] = r.returncode
    print("##### python rc", r.returncode); print("\n".join((r.stdout + r.stderr).splitlines()[-(60 if r.returncode else 4):]), flush=True)
for command in (["check-formulas"], ["rules", "guard"]) if groups.get("checks", True) else ():
    r = child(f"""from importlib.metadata import distributions
entry = next(e for d in distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
sys.argv = ['policyengine-core', *{command!r}, '--base-ref', {word('base')!r}]
sys.exit(entry.load()())""")
    ends[" ".join(command)] = r.returncode
    print("#####", " ".join(command), "rc", r.returncode); print((r.stdout + r.stderr)[-3000:], flush=True)
got = {}
for name, at in (("now", now), ("before", before), ("main", main)):
    git("checkout", "-q", "-f", at); r = child((F / "values.py").read_text()); ends["values " + name] = r.returncode
    if r.returncode: print(r.stderr[-2500:])
    for l in r.stdout.splitlines():
        if l.startswith("VALUE "):
            k, v = json.loads(l[6:]); got.setdefault(k, {})[name] = v
print("##### homes: main | before the repairs | now")
for k, v in got.items():
    a, b, c = (v.get(n, "-") for n in ("main", "before", "now"))
    print(("  " if b == c else "* ") + k, "|", a, "|", b, "|", c)
print("SUMMARY of all parts:", ends)
sys.exit(1 if any(ends.values()) else 0)
