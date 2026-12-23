"""Time and memory for a large batch of made-up homes, main and the change in turn, two rounds."""
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
if len(sys.argv) < 2:
    from chk_lib import BASE, HERE, OUT, REPO, run_all, worktree

    worktree(BASE)
    for turn in (1, 2):
        for label, tree in (("main", BASE), ("new", REPO)):
            run_all([(f"time-{label}-{turn}", tree, HERE / "chk_time.py", [label])], 1)
            print((OUT / f"time-{label}-{turn}.log").read_text()[-1500:], flush=True)
    sys.exit()
import resource, time

import numpy as np
from chk_lib import RULES, households, set_flags
from policyengine_us import Simulation

start = time.time()
sim = Simulation(situation=households(25_000, 6061, 2026))
set_flags(sim, 2026, "annual", 6061)
print(sys.argv[1], sim.populations["household"].count, "homes", sim.populations["person"].count, "people, built in", round(time.time() - start), "s")


def clock(title, names):
    begin = time.time()
    total = sum(float(np.asarray(sim.calculate(n, 2026)).astype(float).sum()) for n in names)
    print(f"  {title}: {time.time() - begin:.1f} s, peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB, total {total:,.0f}", flush=True)


clock("msp_eligible in December", ["msp_eligible"])
clock("Extra Help deeming", ["part_d_lis_deemed_eligible"])
clock("the other changed rules", [r for g in RULES.values() for r in g if r != "part_d_lis_deemed_eligible"])
clock("household net income", ["household_net_income"])
