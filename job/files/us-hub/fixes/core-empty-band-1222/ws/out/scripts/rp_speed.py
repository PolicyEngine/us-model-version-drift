"""Time loading, copying and reading a parameter tree. One process, one version of Core."""
import gc, sys, time, warnings
version, tree = sys.argv[1], sys.argv[2]
import numpy as np
import policyengine_core
from policyengine_core.parameters import ParameterScale, interpolate_parameters, load_parameter_file, uprate_parameters
assert version == "change" or f"/{version}/" in policyengine_core.__file__, policyengine_core.__file__
CT = policyengine_core.__file__.replace("__init__.py", "country_template/parameters")
PATHS = {"us": "/w/us-hub/fixes/ctc-related-1221/ws/repo/policyengine_us/parameters",
         "uk": "/w/uk/policyengine_uk/parameters", "template": CT}
warnings.simplefilter("ignore")
full = [0]
gc.callbacks.append(lambda phase, info: full.__setitem__(0, full[0] + (phase == "start" and info["generation"] == 2)))
def timed(work):
    gc.collect(); full[0] = 0
    began = time.process_time(); result = work(); return result, time.process_time() - began, full[0]
if "nogc" in sys.argv: gc.disable()
if tree == "template":
    _, load, n = timed(lambda: [load_parameter_file(PATHS[tree], "") for _ in range(300)])
    print(f"SPEED template {version}: 300 loads {load:.4f} s", flush=True); sys.exit()
full[0] = 0; began = time.process_time()
root = load_parameter_file(PATHS[tree], ""); load = time.process_time() - began; n = full[0]
interpolate_parameters(root); uprate_parameters(root); both = time.process_time() - began; m = full[0]
_, clone, _ = timed(root.clone)
scales = [d for d in root.get_descendants() if isinstance(d, ParameterScale)]
def read():
    for s in scales:
        for day in ("2024-01-01", "2025-01-01", "2026-01-01"): s(day)
_, first, _ = timed(read)
_, again, _ = timed(lambda: [read() for _ in range(10)])
bases = np.linspace(0, 1e6, 10_000); ready = [s("2026-01-01") for s in scales]
ready = [s for s in ready if len(s.thresholds)]
_, calc, _ = timed(lambda: [s.calc(bases) for s in ready])
one = np.array([5e4]); _, small, _ = timed(lambda: [s.calc(one) for _ in range(20) for s in ready])
print(f"SPEED {tree} {version}{' gc off' if 'nogc' in sys.argv else ''}: load {load:.3f} s ({n} full collections) load+uprate {both:.3f} s ({m}) clone {clone:.3f} read {again:.3f} calc {calc:.3f} calc-one {small:.3f}", flush=True)
