"""Calls to each function, wall time and peak resident memory for one situation, in one pass.

LABEL names the checkout and CASE the situation. Counters wrap each function wherever it is imported,
which costs far less than a profiler.
"""
import collections, functools, os, resource, sys, time
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/scripts")
import lib
import measure_cases as cases
from perf_cases import MIXED
from policyengine_core.populations.group_population import GroupPopulation
from policyengine_core.simulations import Simulation as Core
system = lib.system()
NAMES = ("_ssi_established_spouse_indices", "_ssi_established_marriage", "_ssi_is_married", "_parent_indices",
         "ssi_parental_child_allocation_total", "ssi_student_earnings", "ssi_student_exclusion")
calls = collections.Counter()
own = collections.Counter()


def counted(name, function):
    @functools.wraps(function)
    def wrapper(*args, **kwargs):
        calls[name] += 1
        start = time.perf_counter()
        try:
            return function(*args, **kwargs)
        finally:
            own[name] += time.perf_counter() - start
    wrapper.counted = True
    return wrapper


spaces = [vars(m) for m in list(sys.modules.values()) if getattr(m, "__name__", "").startswith("policyengine_us")]
spaces += [f.__globals__ for v in system.variables.values() for f in v.formulas.values()]
wrappers = {}
for space in {id(s): s for s in spaces}.values():
    for name in NAMES:
        function = space.get(name)
        if callable(function) and not hasattr(function, "counted"):
            space[name] = wrappers.setdefault(function, counted(name, function))


def count(cls, method):
    original = getattr(cls, method)

    @functools.wraps(original)  # Keeps the mark that lets a person's household project this method.
    def wrapper(self, *args, **kwargs):
        calls[method] += 1
        return original(self, *args, **kwargs)
    setattr(cls, method, wrapper)


count(Core, "_calculate")
count(Core, "_run_formula")
count(GroupPopulation, "value_nth_person")
new_branch = Core.get_branch


def get_branch(sim, name="branch", *args, **kwargs):
    calls["branches"] += name not in sim.branches and name != sim.branch_name
    return new_branch(sim, name, *args, **kwargs)


Core.get_branch = get_branch
label = os.environ["LABEL"]
UNIT = 1024 if sys.platform == "linux" else 1  # Linux gives kilobytes, macOS bytes.
FILE = "/w/us-hub/fixes/deeming-speed-1221/ws/out/" + os.environ.get("COUNTS_NAME", "measured") + "-" + label + ".txt"


def main():
    """Measure each case not already in the results file."""
    chosen = os.environ.get("CASES")
    for case, build in {**cases.MEASURED, **MIXED}.items():
        if chosen and case not in chosen.split(","):
            continue
        saved = open(FILE).read() if os.path.exists(FILE) else ""
        if f"{label} {case} " in saved:
            continue
        sit = build()
        calls.clear()
        own.clear()
        before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * UNIT
        cpu = time.process_time()
        wall = lib.timed(sit)
        cpu = time.process_time() - cpu
        after = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * UNIT
        lines = [f"{label} {case} {len(sit['people'])} people wall {wall:.1f} s cpu {cpu:.1f} s peak resident memory {after/1e6:.0f} MB (before the run {before/1e6:.0f} MB)"]
        for name in ("_calculate", "_run_formula", "branches", *NAMES, "value_nth_person"):
            lines.append(f"    {name:40s} {calls[name]:9d}" + (f" {own[name]:8.2f} s" if name in own else ""))
        print("\n".join(lines), flush=True)
        with open(FILE, "a") as f:
            f.write("\n".join(lines) + "\n")


main()
