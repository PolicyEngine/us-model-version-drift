"""On a GitHub runner: main and the new commit as two trees; the recorded homes for 2026 and 2027 and a few rows, one after the other; counts only."""
import json, os, pathlib, re, shutil, subprocess, sys, time
import yaml
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(os.environ["PROBEDIR"]); W = pathlib.Path("/w/tmp/count"); W.mkdir(parents=True, exist_ok=True); HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
word = lambda n: (F / n).read_text().split()[0]
def git(tree, *a): return subprocess.run(["git", "-C", str(tree), *a], check=True, capture_output=True, text=True).stdout.strip()
def tree(name, sha, patch=None, want=None):
    t = pathlib.Path("/w/tree-" + name); subprocess.run(["git", "init", "-q", str(t)], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", str(t), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(20)
    git(t, "checkout", "-q", "FETCH_HEAD")
    if patch:
        git(t, "apply", "--index", str(F / patch)); have = git(t, "write-tree")
        if want: print(name, "is the commit's tree:", have == want, have, flush=True); assert have == want
        git(t, "-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "change")
    return t
def py(code, cores=CORE, **kw): return subprocess.run([sys.executable, "-I", "-B", "-c", code], **kw)
base = tree("base", word("base")); new = tree("new", word("base"), "change.patch", word("tree.txt"))
import draw
recorded = pathlib.Path(os.environ["RECORDED"]).read_text(); L = getattr(yaml, "CSafeLoader", yaml.SafeLoader); cs = []
for s in re.split(r"(?m)^(?=- name: )", recorded):
    if s.startswith("- name:"):
        c = yaml.load(s, L)[0]
        if re.match(r"(count|mine|more|kinds|open|carer|last) 202[67]", c["name"]): cs.append(dict(name=c["name"], period=c["period"], input=c["input"]))
def rows():
    P = draw.P; F = dict(is_in_foster_care=True); S = dict(is_in_secondary_school=True, immigration_status="UNDOCUMENTED"); prop = dict(heating_type="PROPANE", bottled_gas_expense=800, pre_subsidy_electricity_expense=600); gas = dict(heating_type="NATURAL_GAS", gas_expense=800, pre_subsidy_electricity_expense=600); no = dict(heating_type="NATURAL_GAS"); el = dict(heating_type="ELECTRICITY", in_eap_dwelling_type="MOBILE_HOME", pre_subsidy_electricity_expense=900)
    H = [("2027 retiree 60, pension $17,000, foster youth 19 with $29,000, one unit, propane", 2027, [([P(60, 0, pension_income=17000), P(19, 29000, **F)], prop)]), ("2027 the retiree without the youth", 2027, [([P(60, 0, pension_income=17000)], prop)]),
         ("2027 parent $36,000, foster youth 19 in the unit, roommate", 2027, [([P(40, 36000), P(19, **F)], gas), ([P(30)], no)]), ("2027 the same without the youth", 2027, [([P(40, 36000)], gas), ([P(30)], no)]),
         ("2026 disabled parent $14,252.29, child 2, adult $9,617.12, mobile home, both pay electric heat", 2026, [([P(35, 0, social_security_disability=14252.29), P(2)], el), ([P(40, 9617.12)], el)]),
         ("2027 family $36,000 and child 9, student 19 in secondary school $16,000, unrelated adult in prison", 2027, [([P(40, 36000), P(9)], gas), ([P(19, 16000, **S)], no), ([P(30, is_incarcerated=True)], no)]),
         ("2027 host $32,000 with the gas bill, college student $6,000 with the electricity bill", 2027, [([P(39, 32000)], dict(heating_type="NATURAL_GAS", gas_expense=800)), ([P(20, 6000, is_full_time_college_student=True, immigration_status="UNDOCUMENTED")], dict(heating_type="NATURAL_GAS", pre_subsidy_electricity_expense=600))]),
         ("2027 retiree $9,000 and caregiver in one unit, $50,000 for care costs entered as wages, propane", 2027, [([P(80, 0, social_security_retirement=9000), P(45, 50000)], prop)]), ("2027 the same, not entered", 2027, [([P(80, 0, social_security_retirement=9000), P(45)], prop)])]
    return [(a, dict(year=y, pays=True, units=[dict(people=p, bills=b) for p, b in u])) for a, y, u in H]
n = len(cs); cs += [draw.case("row " + a, h["year"], [h]) for a, h in rows()]
def plain(x): return {str(a): plain(b) for a, b in x.items()} if isinstance(x, dict) else [plain(v) for v in x] if isinstance(x, list) else x
(W / "cases.json").write_text(json.dumps([plain(c) for c in cs])); print(n, "recorded cases,", len(cs) - n, "new ones", flush=True)
for t, p in (("base", base), ("new", new)): subprocess.run([sys.executable, "-I", "-B", str(HERE / "sim.py"), str(p), CORE, str(W / "cases.json"), str(W / f"{t}.json")], check=True)
bad = subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys, runpy; sys.path.insert(0, {str(HERE)!r}); sys.argv = ['tally2.py', {str(W)!r}]; runpy.run_path({str(HERE / 'tally2.py')!r}, run_name='__main__')"]).returncode
sys.exit(bad)
