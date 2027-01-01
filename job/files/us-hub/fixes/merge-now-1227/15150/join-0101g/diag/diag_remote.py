"""On a GitHub runner: finds the commit of policyengine-us' main after which a case of a branch changes its answer. PROBEDIR holds base, main, commits.txt (main's commits from old to new) and branch.patch. US + core hub."""
import json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
def git(*a, check=True):
    return subprocess.run(["git", "-C", TREE, *a], check=check, capture_output=True, text=True)
subprocess.run(["git", "init", "-q", TREE], check=True)
def fetch(c):
    for _ in range(3):
        if not git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", c, check=False).returncode:
            return
        time.sleep(15)
    sys.exit("no fetch of " + c)
CODE = r'''
import numpy as np
from policyengine_us import Simulation
def home(donation):
    people = {"head": {"age": {2024: 40}, "employment_income": {2024: 40000}, "charitable_cash_donations": {2024: donation}}, "spouse": {"age": {2024: 40}, "employment_income": {2024: 50000}},
              "child1": {"age": {2024: 8}}, "child2": {"age": {2024: 10}}}
    m = list(people)
    return {"people": people, "tax_units": {"unit": {"members": m, "puerto_rico_income": {2024: 40000}}}, "households": {"home": {"members": m, "state_code": {2024: "PR"}}}}
def show(s, names, label):
    for n in names:
        try:
            print(label, n, np.asarray(s.calculate(n, 2024)).tolist(), flush=True)
        except Exception as e:
            print(label, n, "STOPPED", type(e).__name__, str(e)[:200], flush=True)
s = Simulation(situation=home(20000))
show(s, ["standard_deduction_for_exempt_territory_income", "tax_unit_itemizes", "taxable_income", "income_tax_before_credits"], "ORDER")
s = Simulation(situation=home(20000))
show(s, ["tax_unit_itemizes", "tax_liability_if_itemizing", "tax_liability_if_not_itemizing", "itemized_taxable_income_deductions", "standard_deduction"], "FIRST")
for flag in (True, False):
    b = home(20000); b["tax_units"]["unit"]["tax_unit_itemizes"] = {2024: flag}
    s = Simulation(situation=b)
    show(s, ["taxable_income", "taxable_income_deductions", "income_tax_before_credits", "alternative_minimum_tax", "ctc", "ctc_qualifying_children", "ctc_limiting_tax_liability", "ctc_phase_in", "ctc_phase_in_relevant_earnings", "actc_earned_income", "refundable_ctc", "non_refundable_ctc",
             "eitc", "aca_ptc", "income_tax_capped_non_refundable_credits", "income_tax_refundable_credits", "refundable_credits_denied_by_immigration_status", "income_tax_before_refundable_credits", "income_tax", "pr_refundable_ctc", "filing_status"], "ITEMIZES" if flag else "STANDARD")
'''
def at(c, core=CORE, tail=False):
    fetch(c); git("checkout", "-q", "-f", c); git("clean", "-fdq")
    a = git("apply", "--3way", str(F / "branch.patch"), check=False)
    t = time.time()
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{core!r}, {TREE!r}]\nos.chdir({TREE!r})\n" + CODE], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": os.pathsep.join([core, TREE])})
    out = r.stdout
    got = [l for l in out.split("\n") if l.startswith("ORDER tax_unit_itemizes")]
    print("##", c[:12], "core", core.split("core-")[-1].split("/")[0], "apply", a.returncode, a.stderr.strip()[-200:] if a.returncode else "", got, f"{time.time() - t:.0f} s", flush=True)
    if tail or not got:
        print(out[-6000:], r.stderr[-1500:], flush=True)
    git("reset", "-q", "--hard")
    return got[0].split(" ", 2)[2] if got else "none"
new = at(word("main"), tail=True); old = at(word("base"), tail=True)
print("OLD", old, "NEW", new, flush=True)
if old != new:
    cs = (F / "commits.txt").read_text().split(); lo, hi = -1, len(cs) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if at(cs[mid]) == old:
            lo = mid
        else:
            hi = mid
    print("FIRST NEW ANSWER AT", cs[hi], flush=True)
else:
    alt = "/w/other-core"; v = os.environ.get("OTHER", "3.63.0")
    print(subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--no-deps", "--target", alt + "/core-" + v, "policyengine-core==" + v], capture_output=True, text=True).stderr[-500:])
    p = alt + "/core-" + v
    print("OTHER CORE", at(word("main"), core=p, tail=True), at(word("base"), core=p), flush=True)
