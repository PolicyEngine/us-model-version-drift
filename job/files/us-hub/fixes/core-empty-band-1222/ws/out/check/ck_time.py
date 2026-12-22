"""Time one US load, and the load with uprating, for one version of Core."""
import gc, sys, time, warnings
warnings.simplefilter("ignore")
import policyengine_core
from policyengine_core.parameters import interpolate_parameters, load_parameter_file, uprate_parameters
version, tree = sys.argv[1:3]
if version != "change": assert f"/{version}/" in policyengine_core.__file__
full = [0]; gc.callbacks.append(lambda phase, info: full.__setitem__(0, full[0] + (phase == "start" and info["generation"] == 2)))
began = time.process_time(); root = load_parameter_file(tree, ""); load = time.process_time() - began; n = full[0]
interpolate_parameters(root); uprate_parameters(root); both = time.process_time() - began
print("TIME", version, f"{load:.3f} {n} {both:.3f} {full[0]}", flush=True)
