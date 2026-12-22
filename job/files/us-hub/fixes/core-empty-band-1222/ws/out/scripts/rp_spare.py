"""Time one US load, and the load with uprating, for main, for main keeping one spare list for each scale or bracket, and for the change."""
import gc, sys, time, warnings
warnings.simplefilter("ignore")
version, spare = sys.argv[1:3]
import policyengine_core
from policyengine_core.parameters import ParameterScale, ParameterScaleBracket, interpolate_parameters, load_parameter_file, uprate_parameters
assert version == "change" or f"/{version}/" in policyengine_core.__file__, policyengine_core.__file__
kind = {"scale": ParameterScale, "bracket": ParameterScaleBracket}.get(spare)
kept = [0]
if kind:
    plain = kind.__init__
    def __init__(self, *args, **kwargs):
        plain(self, *args, **kwargs); self.spare = []; kept[0] += 1
    kind.__init__ = __init__
full = [0]
gc.callbacks.append(lambda phase, info: full.__setitem__(0, full[0] + (phase == "start" and info["generation"] == 2)))
began = time.process_time()
root = load_parameter_file("/w/us-hub/fixes/ctc-related-1221/ws/repo/policyengine_us/parameters", "")
load = time.process_time() - began; n = full[0]
interpolate_parameters(root); uprate_parameters(root); both = time.process_time() - began
print(f"SPARE py{sys.version_info.minor} {version} {spare} {load:.3f} {n} {both:.3f} {full[0]} {kept[0]}", flush=True)
