import sys, time, statistics, warnings
import rv_common
if sys.argv[1] == "before": rv_common.replace()
import policyengine_core.parameters as P
from policyengine_core.parameters import parameter_scale as m
assert ("base_parameter_scale" in m.__file__) == (sys.argv[1] == "before")
p = "/w/us-hub/fixes/core-empty-band-1222/ws/repo/policyengine_core/country_template/parameters"
warnings.simplefilter("ignore"); ts = []
for _ in range(200):
    t = time.perf_counter(); P.load_parameter_file(p, ""); ts.append(time.perf_counter() - t)
print(f"LOAD country_template {sys.argv[1]}: 200 loads {sum(ts):.3f}s, median {statistics.median(ts)*1e3:.2f} ms", flush=True)
