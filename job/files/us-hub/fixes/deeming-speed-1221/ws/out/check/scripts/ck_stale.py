"""One made-up family on the main simulation: tax first, then the child's parent ids change, then SSI."""
import os, sys
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/check/scripts")
os.environ["CK_ONLY"], os.environ["CK_GROUP"] = "nothing", "-stale"
import numpy as np
from ck_leads import LABEL, WORK, build, simulate
situation = build(("TX", WORK()))


def show(title, first, branch=False):
    sim = simulate(situation)
    if first:
        sim.calculate(first, 2027)
    if branch:
        sim = sim.get_branch("changed")
    for name in ("parent_1_id", "parent_2_id"):
        sim.set_input(name, 2027, np.zeros(4))
    print(LABEL, title, "| SSI", np.array(sim.calculate("ssi", 2027)).tolist(), "| deemed from parents", np.array(sim.calculate("ssi_unearned_income_deemed_from_ineligible_parent", 2027)).tolist(), flush=True)


print(LABEL, "as given | SSI", np.array(simulate(situation).calculate("ssi", 2027)).tolist())
show("ids removed at the start", None)
for first in ("eitc", "ctc", "income_tax", "state_income_tax", "is_parent", "household_tax", "is_medicaid_eligible"):
    show(f"{first} calculated first", first)
show("eitc calculated first, ids removed in a branch", "eitc", branch=True)
