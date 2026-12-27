"""On a GitHub runner: the whole change on today's main: the formula check and the rules guard against that main, the Indiana cases with core 3.54.0, and trials that take one condition back at a time."""
import os, pathlib, re, shutil, subprocess, sys, time
F = pathlib.Path(os.environ["PROBEDIR"]); word = lambda n: (F / n).read_text().split()[0]
def git(tree, *a): return subprocess.run(["git", "-C", str(tree), *a], check=True, capture_output=True, text=True).stdout.strip()
H = pathlib.Path(__file__).resolve().parent; print("##### kept homes", flush=True); subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys, runpy; sys.path[:0] = [{str(H)!r}, {str(pathlib.Path(os.environ['TALLY']).parent)!r}]; runpy.run_path({str(H / 'kept.py')!r}, run_name='__main__')"], check=True)
now = pathlib.Path("/w/tree-now"); subprocess.run(["git", "init", "-q", str(now)], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", str(now), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("newmain")]).returncode: break
    time.sleep(20)
git(now, "checkout", "-q", "FETCH_HEAD"); print("main", git(now, "rev-parse", "HEAD"), flush=True); git(now, "apply", "--index", str(F / "whole.patch")); print(git(now, "diff", "--cached", "--stat")[-400:], flush=True)
git(now, "-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "change")
c54 = "/w/tmp/core-3.54.0"; subprocess.run([shutil.which("uv"), "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", c54, "policyengine-core==3.54.0"], check=True)
for cmd in (["check-formulas"], ["rules", "guard"]):
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{c54!r}, {str(now)!r}]\nos.chdir({str(now)!r})\nsys.argv = ['policyengine-core', *{cmd!r}, '--base-ref', {word('newmain')!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"], capture_output=True, text=True); print("\n##### " + " ".join(cmd), "rc", r.returncode, "\n" + (r.stdout + r.stderr)[-2500:], flush=True)
E = "policyengine_us/tests/policy/baseline/gov/states/in/ihcda/eap"; V = "policyengine_us/variables/gov/states/in/ihcda/eap/"
def yaml_run(files):
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{c54!r}, {str(now)!r}]\nos.chdir({str(now)!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({str(now)!r}, p) for p in {files!r}], {{'verbose': False}}))"], capture_output=True, text=True)
    out = re.sub(r"\x1b\[[0-9;]*m", "", r.stdout + r.stderr); return r.returncode, sorted(set(re.findall(r"Case \d+", "\n".join(re.findall(r"Test '[^\n]*'|FAILED [^\n]*", out)))), key=lambda c: int(c[5:])), re.findall(r"\d+ (?:passed|failed)[^\n]*", out)[-1:]
print("\nIndiana folder on this main with the change, core 3.54.0:", yaml_run([E]), flush=True); print("\n##### TRIALS, one condition at a time (cases that fail)", flush=True)
X, S = V + "in_eap_possible_exchange_student.py", V + "in_eap_separate_household.py"; back = "        # If anyone else shares the SPM unit, the student looks like a relative too.\n"; every = "person.spm_unit.all(noncitizen & (secondary | college))"
for nm, f, a, b in (("the old rule on bills", X, back, "        college = college & (person.spm_unit(\"pre_subsidy_electricity_expense\", period) == 0)\n"), ("the old rule on sharing a unit", X, back, "        college = college & (person.spm_unit.nb_persons() == 1)\n"),
                    ("no rule on dependents", X, 'period) & ~person(\n            "is_tax_unit_dependent", period\n        )\n', "period)\n"), ("no rule on citizens", X, every, "person.spm_unit.all(secondary | college)"), ("no college students", X, every, "person.spm_unit.all(noncitizen & secondary)"), ("no students in secondary school", X, every, "person.spm_unit.all(noncitizen & college)"),
                    ("one such student in a unit is enough", X, every, "person.spm_unit.any(noncitizen & (secondary | college))"), ("others left out settle it", S, "has_roommate | other_left_out | stipend_known", "has_roommate | stipend_known"), ("a waiver stipend settles it", S, "has_roommate | other_left_out | stipend_known", "has_roommate | other_left_out"), ("roommates settle it", S, "has_roommate | other_left_out | stipend_known", "other_left_out | stipend_known")):
    p = now / f; was = p.read_text(); assert was.count(a) == 1, nm; p.write_text(was.replace(a, b)); print("  ", nm, yaml_run([E]), flush=True); p.write_text(was)
