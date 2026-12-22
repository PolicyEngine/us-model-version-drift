"""Time and memory for a national-size batch of made-up households, main against the change, one process at a time."""
import os, sys, time

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from code_lib import BASE, HERE, OUT, REPO, changed, child, main_tree

if len(sys.argv) < 2:
    main_tree()
    OUT.mkdir(parents=True, exist_ok=True)
    rules = ",".join(p.rsplit("/", 1)[1][:-3] for p in changed())
    for order in ("rules", "net"):
        for label, tree in (("main", BASE), ("new", REPO)):
            log = OUT / f"timing-{order}-{label}.log"
            code = child(tree, HERE / "code_timing.py", order, label, rules, log=log).wait()
            print(order, label, "exit", code, log.read_text()[-900:], flush=True)
    sys.exit()

import resource

import numpy as np
from code_lib import households, set_flags

order, label, rules = sys.argv[1], sys.argv[2], sys.argv[3].split(",")
NUMBER = int(os.environ.get("AM_HOMES", "40000"))
from policyengine_us import Simulation
from policyengine_us.system import system

start = time.time()
simulation = Simulation(situation=households(NUMBER, 9, 2026, system))
set_flags(simulation, 2026, "vary", 9)
print(label, NUMBER, "households", simulation.populations["person"].count, "people, built in", round(time.time() - start), "s", flush=True)


def clock(title, names):
    begin = time.time()
    for name in names:
        simulation.calculate(name, 2026)
    print(f"  {title}: {time.time() - begin:.1f} s, peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB", flush=True)


others = [r for r in rules if r != "part_d_lis_deemed_eligible"]
if order == "rules":
    clock("Extra Help deeming alone", ["part_d_lis_deemed_eligible"])
    clock("then the other changed rules", others)
else:
    clock("household net income", ["household_net_income"])
    clock("then every changed rule", rules)
