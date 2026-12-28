"""On a GitHub runner: every YAML test case that has a tax unit of minors only and enters no roles, on the joined change; the failing ones on main too."""
import copy, os, pathlib, subprocess, sys, time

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
print("ran at", word("head"), "tree is the commit's tree:", git("write-tree") == word("tree.txt"), flush=True)
import yaml
Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


class Dates(Loader):
    pass


Dates.yaml_implicit_resolvers = {k: [x for x in v if "timestamp" not in x[0]] for k, v in Loader.yaml_implicit_resolvers.items()}


def least(value):
    values = value.values() if isinstance(value, dict) else [value]
    try: return max(float(x) for x in values if x is not None)
    except Exception: return None


def minors_only(case):
    i = case.get("input") or {}
    if not isinstance(i, dict): return False
    people = i.get("people") or i.get("persons")
    if not isinstance(people, dict):
        a = least(i["age"]) if "age" in i and not isinstance(i["age"], list) else None
        return a is not None and a < 18
    child = {}
    for n, p in people.items():
        p = p or {}
        a = least(p["age"]) if "age" in p else None
        child[n] = a is not None and a < 18 and not any(k in p for k in ("is_tax_unit_head", "tax_unit_role_input"))
    units = i.get("tax_units")
    if isinstance(units, dict):
        groups, listed = [], set()
        for g in units.values():
            m = (g or {}).get("members", [])
            m = m if isinstance(m, list) else [m]
            groups.append(m); listed |= set(map(str, m))
        groups += [[n] for n in people if str(n) not in listed]
    else:
        groups = [list(people)]
    return any(g and all(child.get(n, False) for n in g) for g in groups)


t0, found, files = time.time(), {}, 0
for path in sorted((pathlib.Path(TREE) / "policyengine_us/tests").rglob("*.yaml")):
    text = path.read_text()
    files += 1
    try: cases = yaml.load(text, Loader=Dates)
    except Exception as e: print("not read", path, repr(e)[:80]); continue
    cases = cases if isinstance(cases, list) else [cases]
    hit = [c for c in cases if isinstance(c, dict) and minors_only(c)]
    if hit: found[path] = hit
print(files, "test files,", len(found), "with a tax unit of minors only,", sum(map(len, found.values())), "cases", round(time.time() - t0), "s", flush=True)
new = pathlib.Path(TREE) / "policyengine_us/tests/minors_only"
new.mkdir()
names = []
for n, (path, cases) in enumerate(found.items()):
    rel = str(path.relative_to(pathlib.Path(TREE) / "policyengine_us/tests"))
    for k, c in enumerate(cases):
        c = copy.deepcopy(c); c["name"] = f"[{rel}] {c.get('name', '')}"
        names.append(c)
SIZE = 400
for n in range(0, len(names), SIZE):
    (new / f"part{n // SIZE:03}.yaml").write_text(yaml.dump(names[n:n + SIZE], sort_keys=False, allow_unicode=True))
run = lambda: subprocess.run([sys.executable, "-I", "-B", "-c", f"""import os, sys
sys.path[:0] = [{CORE!r}, {TREE!r}]
os.chdir({TREE!r})
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{str(new)!r}], {{'verbose': False}}))"""], capture_output=True, text=True)
import re
ends = {}
for state in ("NOW", "MAIN"):
    if state == "MAIN": git("checkout", "-q", "-f", "HEAD")
    r = run()
    ends[state] = r.returncode
    lines = (r.stdout + r.stderr).splitlines()
    keep = [l[:420] for l in lines if re.search(r"^(FAILED|ERROR)|\d+ (passed|failed)|AssertionError|is_tax|@|differs", l)]
    print("#####", state, "rc", r.returncode, "lines", len(lines)); print("\n".join(keep[-330:]), flush=True)
print("SUMMARY of all parts:", ends)
