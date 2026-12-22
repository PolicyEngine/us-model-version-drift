"""Maine TANF for working parents who live with a child or spouse on SSI: main, and the change."""
import json, pathlib, subprocess, sys

REPO = pathlib.Path("/w/us-hub/fixes/pr-1221/11104/ws/repo")
MAIN = "20a2bd7f49e1b1bd34532465a792040caa2ce311"
CHILD = r'''
import sys, numpy as np
sys.path.insert(0, sys.argv[1])
import policyengine_us
assert policyengine_us.__file__.startswith(sys.argv[1]), policyengine_us.__file__
from policyengine_us import Simulation
def house(people, pairs):
    out = {}
    for name, p in people.items():
        out[name] = {k: ({f"2026-{m:02d}": v for m in range(1, 13)} if k == "receives_ssi" else {"2026": v}) for k, v in p.items()}
    names = list(people)
    return Simulation(situation={"people": out, **{g: {"u": {"members": names}} for g in ("tax_units", "spm_units", "families")},
        "marital_units": {"m%d" % i: {"members": p} for i, p in enumerate(pairs)}, "households": {"u": {"members": names, "state_code": {"2026": "ME"}}}})
def parent(earn=0, ss=0): return {"age": 30, "is_tax_unit_head_or_spouse": True, "employment_income_before_lsr": earn * 12, "social_security": ss * 12}
sick = {"age": 8, "is_tax_unit_dependent": True, "receives_ssi": True, "is_ssi_disabled": True}
kid = {"age": 5, "is_tax_unit_dependent": True}
spouse = {"age": 30, "is_tax_unit_head_or_spouse": True, "receives_ssi": True, "is_ssi_disabled": True}
one = [["a"], ["b"], ["c"]]
two = [["a", "b"], ["c"]]
H = {
 "parent earns $1,500, child 8 on SSI, child 5": ({"a": parent(1500), "b": sick, "c": kid}, one),
 "parent earns $2,000, child 8 on SSI, child 5": ({"a": parent(2000), "b": sick, "c": kid}, one),
 "parent gets $600 Social Security, child 8 on SSI, child 5": ({"a": parent(0, 600), "b": sick, "c": kid}, one),
 "parent earns $1,500, spouse on SSI, child 5": ({"a": parent(1500), "b": spouse, "c": kid}, two),
 "parent earns $1,000, child 8 on SSI, no other child": ({"a": parent(1000), "b": sick}, [["a"], ["b"]]),
}
for name, (people, pairs) in H.items():
    sim = house(people, pairs)
    print("  ", name, {v: [round(float(np.asarray(sim.calculate(v, m)).sum()), 2) for m in ("2026-09", "2026-10")]
          for v in ("ssi", "me_tanf_standard_of_need", "me_tanf_maximum_benefit", "me_tanf_countable_income", "me_tanf_income_eligible", "me_tanf")},
          "net income 2026", round(float(sim.calculate("household_net_income", "2026").sum())))
'''
path = REPO.parent / "tmp/main-tree"
subprocess.run(["git", "-C", str(REPO), "worktree", "add", "-f", "--detach", str(path), MAIN], check=True, capture_output=True)
for name, tree in (("main", path), ("change", REPO)):
    head = "import sys; sys.path[:0]=%r\n" % [p for p in sys.path if "core-" in p]
    done = subprocess.run([sys.executable, "-B", "-c", head + CHILD, str(tree)], capture_output=True, text=True)
    print(name, done.stdout if done.returncode == 0 else done.stderr[-2500:])
