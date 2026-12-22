import sys, time, gc
which, tree = sys.argv[1], sys.argv[2]
import rv_common
if which == "before": rv_common.replace()
import policyengine_core.parameters as P
from policyengine_core.parameters.parameter_scale import ParameterScale
import policyengine_core.parameters.parameter_scale as mod
assert ("base_parameter_scale" in mod.__file__) == (which == "before"), mod.__file__
path = {"us": "/w/us-hub/fixes/ctc-related-1221/ws/repo/policyengine_us/parameters",
        "country_template": "/w/us-hub/fixes/core-empty-band-1222/ws/repo/policyengine_core/country_template/parameters"}[tree]
import warnings; warnings.simplefilter("ignore")
t, c = time.perf_counter(), time.process_time()
root = P.load_parameter_file(path, "")
wall, cpu = time.perf_counter() - t, time.process_time() - c
scales = [d for d in root.get_descendants() if isinstance(d, ParameterScale)]
extra = ""
if which == "after":
    t = time.process_time()
    n = 0
    for s in scales:
        n += len(tuple(mod._file_duplicates([mod._histories(b) for b in s.brackets])))
    extra = f" | recording step alone {time.process_time()-t:.2f}s cpu; pairs recorded {n} (attribute total {sum(len(s._file_duplicates) for s in scales)}); scales with a pair {[s.name for s in scales if s._file_duplicates]}"
print(f"LOAD {tree} {which}: wall {wall:.2f}s cpu {cpu:.2f}s scales {len(scales)}{extra}", flush=True)
