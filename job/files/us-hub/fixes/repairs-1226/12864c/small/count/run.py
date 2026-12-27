"""On a GitHub runner: main, the commit before and the new commit as three trees; draw the homes, work out every award once per tree, one after the other, count. Then the formula check on today's main and trials without single rules."""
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
base = tree("base", word("base")); old = tree("old", word("base"), "old.patch", word("old.tree")); new = tree("new", word("base"), "change.patch", word("tree.txt"))
import draw
recorded = pathlib.Path(os.environ["RECORDED"]).read_text(); L = getattr(yaml, "CSafeLoader", yaml.SafeLoader); cs = []
for s in re.split(r"(?m)^(?=- name: )", recorded):
    if s.startswith("- name:"):
        c = yaml.load(s, L)[0]
        if "spm_units" in c["input"] and "households" in c["input"]: cs.append(dict(name=c["name"], period=c["period"], input=c["input"]))
n = len(cs); cs += draw.cases()
def plain(x): return {str(a): plain(b) for a, b in x.items()} if isinstance(x, dict) else [plain(v) for v in x] if isinstance(x, list) else x
(W / "cases.json").write_text(json.dumps([plain(c) for c in cs])); print(n, "recorded cases,", len(cs) - n, "new ones", flush=True)
for t, p in (("base", base), ("old", old), ("new", new)): subprocess.run([sys.executable, "-I", "-B", str(HERE / "sim.py"), str(p), CORE, str(W / "cases.json"), str(W / f"{t}.json")], check=True)
bad = subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys, runpy; sys.path.insert(0, {str(HERE)!r}); sys.argv = ['tally.py', {str(W)!r}]; runpy.run_path({str(HERE / 'tally.py')!r}, run_name='__main__')"]).returncode
E = "policyengine_us/tests/policy/baseline/gov/states/in/ihcda/eap"; V = "policyengine_us/variables/gov/states/in/ihcda/eap/"
def yaml_run(t, files, core=CORE):
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{core!r}, {str(t)!r}]\nos.chdir({str(t)!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({str(t)!r}, p) for p in {files!r}], {{'verbose': False}}))"], capture_output=True, text=True)
    out = re.sub(r"\x1b\[[0-9;]*m", "", r.stdout + r.stderr); return r.returncode, sorted(set(re.findall(r"Case \d+", "\n".join(re.findall(r"Test '[^\n]*'|FAILED [^\n]*", out)))), key=lambda c: int(c[5:])), re.findall(r"\d+ (?:passed|failed)[^\n]*", out)[-1:]
print("\n##### TODAY'S MAIN WITH THE CHANGE", word("main"), flush=True)
now = tree("now", word("main"), "change.patch"); c54 = "/w/tmp/core-3.54.0"; subprocess.run([shutil.which("uv"), "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", c54, "policyengine-core==3.54.0"], check=True)
for cmd in (["check-formulas"], ["rules", "guard"]):
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{c54!r}, {str(now)!r}]\nos.chdir({str(now)!r})\nsys.argv = ['policyengine-core', *{cmd!r}, '--base-ref', {word('main')!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"], capture_output=True, text=True); print(" ".join(cmd), "rc", r.returncode, "\n" + (r.stdout + r.stderr)[-2500:], flush=True)
print("Indiana folder on today's main with the change, core 3.54.0:", yaml_run(now, [E], c54), flush=True)
print("\n##### TRIALS WITHOUT ONE RULE (cases that fail)", flush=True); print("new commit as it is", yaml_run(new, [E]), flush=True)
X, S, G = V + "in_eap_possible_exchange_student.py", V + "in_eap_separate_household.py", V + "in_eap_eligible.py"
for nm, f, a, b in (("no rule that the student is alone in the SPM unit", X, "            & (spm_unit.nb_persons() == 1)\n", ""), ("no rule on dependents", X, '            & ~person("is_tax_unit_dependent", period)\n', ""), ("no rule on bills", X, "            & (bills == 0)\n", ""), ("no college students", X, "(secondary | college)", "secondary"),
                    ("no rule on citizens", X, "noncitizen & (secondary | college)", "(secondary | college)"), ("the foster rule of the commit before", S, "adult & foster & ~person.spm_unit.any(adult & ~foster)", "adult & person.spm_unit.all(foster)"), ("students can apply", G, ") & ~exchange_student", ")"), ("no student kind for two other units", S, "            | student_home\n", "")):
    p = new / f; was = p.read_text(); assert was.count(a) == 1, nm; p.write_text(was.replace(a, b)); print("  ", nm, yaml_run(new, [E]), flush=True); p.write_text(was)
sys.exit(bad)
