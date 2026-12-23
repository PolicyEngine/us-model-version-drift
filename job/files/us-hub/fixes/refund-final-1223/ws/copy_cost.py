"""How long, and how much memory, one reform takes after more dates are read."""
import gc, resource, time, sys
from policyengine_us.system import system
from policyengine_us.reforms.congress.tlaib.end_child_poverty_act import end_child_poverty_act
import policyengine_us, policyengine_core, platform
from importlib.metadata import version
print("python", platform.python_version(), "us", version("policyengine_us") if False else "", "core", version("policyengine_core"), flush=True)
def rss():
    for l in open("/proc/self/status"):
        if l.startswith("VmRSS"): return int(l.split()[1]) / 1e6
def peak(): return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6
def touch(node):
    """Read every parameter under a node, as formulas do over many tests."""
    for name in list(getattr(node, "_children", {})):
        child = getattr(node, name)
        if hasattr(child, "_children"): touch(child)
dates = [f"{y}-{m:02d}-01" for y in range(2026, 2014, -1) for m in range(1, 13)]
done = 0
for target in (0, 1, 6, 24, 60):
    while done < target:
        touch(system.parameters(dates[done])); done += 1
    gc.collect(); before = rss(); t = time.time()
    changed = end_child_poverty_act(system)
    took = time.time() - t; during = peak()
    del changed; gc.collect()
    print(f"{done:3d} dates read: {took:6.1f} s, memory {before:.2f} GB before, highest so far {during:.2f} GB", flush=True)
