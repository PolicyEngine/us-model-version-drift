"""Time one load of a parameter tree, with the time spent collecting garbage counted apart."""
import gc, sys, time, warnings
version, tree = sys.argv[1], sys.argv[2]
import policyengine_core
from policyengine_core.parameters import ParameterScale, load_parameter_file
assert f"/{version}/" in policyengine_core.__file__ or version == "new", policyengine_core.__file__
PATHS = {"us": "/w/us-hub/fixes/ctc-related-1221/ws/repo/policyengine_us/parameters",
         "uk": "/w/uk/policyengine_uk/parameters"}
warnings.simplefilter("ignore")
spent = {"start": 0.0, "total": 0.0}
counts = [0, 0, 0]
def watch(phase, info):
    if phase == "start":
        spent["start"] = time.perf_counter()
    else:
        spent["total"] += time.perf_counter() - spent["start"]
        counts[info["generation"]] += 1
gc.callbacks.append(watch)
gc.collect()
spent["total"] = 0.0
counts[:] = [0, 0, 0]
if "nogc" in sys.argv:
    gc.disable()
began = time.process_time()
root = load_parameter_file(PATHS[tree], "")
took = time.process_time() - began
scales = sum(isinstance(d, ParameterScale) for d in root.get_descendants())
print(f"LOAD {tree} {version}{' gc off' if 'nogc' in sys.argv else ''}: {took:.3f} s, of it garbage collection {spent['total']:.3f} s, collections {counts}, scales {scales}", flush=True)
