"""On a GitHub runner, core 3.54.0: main, the public commit and the final commit as three trees; draw the homes, work out every award once per tree, one after the other, and count; the formula check against main; two trials."""
import copy, json, os, pathlib, re, subprocess, sys, time
import yaml
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(os.environ["PROBEDIR"]); W = pathlib.Path("/w/tmp/count"); W.mkdir(parents=True, exist_ok=True); HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
word = lambda n: (F / n).read_text().split()[0]
def git(t, *a): return subprocess.run(["git", "-C", str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
def tree(name, sha, patch=None):
    t = pathlib.Path("/w/tree-" + name); subprocess.run(["git", "init", "-q", str(t)], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", str(t), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(20)
    git(t, "checkout", "-q", "FETCH_HEAD"); print(name, "at", git(t, "rev-parse", "HEAD"), flush=True)
    if patch:
        git(t, "apply", "--index", str(F / patch)); have = git(t, "write-tree"); print(name, "is the final commit's tree:", have == word("tree.txt"), have, flush=True); assert have == word("tree.txt")
        git(t, "-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "change")
    return t
main, old, new = tree("main", word("main")), tree("old", word("base")), tree("new", word("main"), "whole.patch")
import calc as k, homes as g
L = getattr(yaml, "CSafeLoader", yaml.SafeLoader); cs = []
def plain(x): return {str(a): plain(b) for a, b in x.items()} if isinstance(x, dict) else [plain(v) for v in x] if isinstance(x, list) else x
def without(c):
    """a recorded case without the people whom Section 3.3 leaves out, SPM units as they are"""
    y = int(str(c["period"])[:4]); I = copy.deepcopy(c["input"]); pe = I["people"]
    def gone(p): return any(all(k.months(p.get(f, False), y)) for f in (k.AW5 if p["age"] >= 18 else g.ANY_AGE + ["is_in_foster_care"]))
    drop = {n for n, p in pe.items() if gone(p)}; I["people"] = {n: p for n, p in pe.items() if n not in drop}
    for e in ("tax_units", "spm_units", "households", "families", "marital_units"):
        if e in I: I[e] = {n: dict(u, members=[p for p in u["members"] if p not in drop]) for n, u in I[e].items() if any(p not in drop for p in u["members"])}
    return dict(name=c["name"] + " A", period=c["period"], input=I, twin=1)
for s in re.split(r"(?m)^(?=- name: )", pathlib.Path(os.environ["RECORDED"]).read_text()):
    if re.match(r"- name: (count|sweep|mine|more|kinds|open|carer|last|old) ", s):
        c = yaml.load(s, L)[0]; c = dict(name=c["name"], period=c["period"], input=c["input"]); cs.append(c)
        if c["name"].startswith("old "): cs.append(without(c))
n = len(cs)
for nm, hs in g.draws(): cs += [g.case(nm, hs), dict(g.case(nm + " A", [g.apart(h) for h in hs]), twin=1), dict(g.case(nm + " B", [g.together(h) for h in hs]), twin=1)]
cs += [g.case(nm, hs) for nm, hs in g.examples()]
E = "policyengine_us/tests/policy/baseline/gov/states/in/ihcda/eap"
for c in yaml.load((new / E / "integration.yaml").read_text(), L):
    if re.match(r"Case (4|21|26|30|35|36|39|40),", c["name"]) and "people" in c["input"]: cs.append(dict(name="CASE " + c["name"][:60], period=c["period"], input=c["input"]))
(W / "cases.json").write_text(json.dumps([plain(c) for c in cs])); print(n, "recorded cases and twins,", len(cs) - n, "others", flush=True)
for t, q, tw in (("main", main, 1), ("old", old, 0), ("new", new, 0)): subprocess.run([sys.executable, "-I", "-B", str(HERE / "sim.py"), str(q), CORE, str(W / "cases.json"), str(W / f"{t}.json"), str(tw)], check=True)
r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys, runpy; sys.path.insert(0, {str(HERE)!r}); sys.argv = ['tally.py', {str(W)!r}]; runpy.run_path({str(HERE / 'tally.py')!r}, run_name='__main__')"], capture_output=True, text=True); print(r.stdout, r.stderr[-3000:], flush=True); bad = r.returncode
for cmd in (["check-formulas"], ["rules", "guard"]):
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {str(new)!r}]\nos.chdir({str(new)!r})\nsys.argv = ['policyengine-core', *{cmd!r}, '--base-ref', {word('main')!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"], capture_output=True, text=True); print("\n##### " + " ".join(cmd), "rc", r.returncode, "\n" + (r.stdout + r.stderr)[-2500:], flush=True); bad |= r.returncode
def cases():
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {str(new)!r}]\nos.chdir({str(new)!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [{str(new / E)!r}], {{'verbose': False}}))"], capture_output=True, text=True)
    out = re.sub(r"\x1b\[[0-9;]*m", "", r.stdout + r.stderr); return r.returncode, sorted(set(re.findall(r"Case \d+", "\n".join(re.findall(r"Test '[^\n]*'|FAILED [^\n]*", out)))), key=lambda c: int(c[5:])), re.findall(r"\d+ (?:passed|failed)[^\n]*", out)[-1:]
print("\nIndiana folder:", cases(), flush=True); p = new / "policyengine_us/variables/gov/states/in/ihcda/eap/in_eap_household_member.py"; was = p.read_text(); a = "settled = where(p.boarder_counted, ~separate, one_unit)"; assert was.count(a) == 1
for nm, b in (("the rule of the public commit", a.replace("one_unit)", "True)")), ("nobody left out through 2025", a.replace("one_unit)", "False)"))): p.write_text(was.replace(a, b)); print("trial:", nm, cases(), flush=True)
p.write_text(was); sys.exit(1 if bad else 0)
