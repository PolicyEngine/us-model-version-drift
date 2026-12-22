"""Memory and time of household_net_income for many copies of a Virginia household.

MODE=trace measures with tracemalloc; MODE=wall times it without. TREE is the
folder that holds policyengine_us, COUNT the number of copies.
"""

import gc
import os
import sys
import time
import tracemalloc

W = "/w/us-hub/fixes/branch-release-1221/ws"
sys.path[:0] = [f"{W}/out/scripts", os.environ["TREE"]]

import numpy as np
import policyengine_core.simulations.simulation as core
import policyengine_us
from held import arrays_held, buffers
from situations import three_generations
from policyengine_us import Simulation

assert policyengine_us.__file__.startswith(os.environ["TREE"])
MODE, COUNT = os.environ["MODE"], int(os.environ.get("COUNT", 5000))
MB = 1e6
axes = [[{"name": "employment_income", "min": 9_000, "max": 60_000, "count": COUNT, "index": 0, "period": "2026"}]]
simulation = Simulation(situation=three_generations("VA", axes=axes))
print("people", simulation.populations["person"].count, "tree", os.environ["TREE"], flush=True)
seen = []
leave = core._Frame.__exit__


def report(frame, *details):
    if not frame.outer and frame.simulation is simulation and not seen:
        seen.append(True)
        if MODE == "trace":
            now, peak = tracemalloc.get_traced_memory()
            print(f"traced memory at the end of the outer calculation {now / MB:.1f} MB, peak {peak / MB:.1f} MB")
        made = frame.created_branches
        gone = [b for b, (parent, name) in made.items() if parent.branches.get(name) is not b]
        kept = [b for b in made if b not in set(gone)]
        inside = {id(b) for b in gone}
        # A branch created from a removed one goes with it.
        changed = True
        while changed:
            more = [b for b in kept if id(b.parent_branch) in inside]
            inside |= {id(b) for b in more}
            kept = [b for b in kept if id(b) not in inside]
            changed = bool(more)
        live = {}
        for one in [simulation, *kept]:
            live |= buffers(arrays_held(one))
        total = {}
        for one in made:
            if id(one) not in inside:
                continue
            held = {k: v for k, v in buffers(arrays_held(one)).items() if k not in live}
            total |= held
            path, up = [], one
            while up is not None:
                path.append(up.branch_name)
                up = up.parent_branch
            print(f"  removed branch {'/'.join(reversed(path))}: {sum(held.values()) / MB:.2f} MB in {len(held)} arrays")
        print(f"branches created {len(made)}, removed (or inside a removed one) {len(inside)}")
        print(f"bytes held only by removed branches {sum(total.values()) / MB:.1f} MB")
        print(f"bytes held by the simulation and its kept branches {sum(live.values()) / MB:.1f} MB")
        copies = {id(c[5]): len(c[5][3]) for c in frame.changes if c[5] is not None}
        print(f"_Frame.changes: {len(frame.changes)} records, {sum(copies.values())} bytes of byte copies")
        others = buffers(arrays_held(simulation))
        print(f"  the simulation itself: {sum(others.values()) / MB:.1f} MB")
        for one in kept:
            held = {k: v for k, v in buffers(arrays_held(one)).items() if k not in others}
            others |= held
            print(f"  kept branch {one.branch_name} of {one.parent_branch.branch_name}: {sum(held.values()) / MB:.1f} MB of its own")
    return leave(frame, *details)


core._Frame.__exit__ = report
gc.collect()
if MODE == "trace":
    tracemalloc.start()
started = time.perf_counter()
cpu = time.process_time()
value = simulation.calculate(os.environ.get("VARIABLE", "household_net_income"), 2026)
print(f"wall {time.perf_counter() - started:.1f} s, cpu {time.process_time() - cpu:.1f} s, sum {np.asarray(value, dtype=np.float64).sum()!r}")
if MODE == "trace":
    print(f"peak traced over the calculation {tracemalloc.get_traced_memory()[1] / MB:.1f} MB")
