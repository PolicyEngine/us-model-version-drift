"""Time one load of the US parameters after making some spare objects, or one build of the US system."""
import gc, sys, time, warnings
warnings.simplefilter("ignore")
version, what = sys.argv[1:3]
import policyengine_core
assert version == "change" or f"/{version}/" in policyengine_core.__file__, policyengine_core.__file__
spent = [0.0, 0]; mark = [0.0]
def note(phase, info):
    if phase == "start": mark[0] = time.process_time()
    else: spent[0] += time.process_time() - mark[0]; spent[1] += info["generation"] == 2
if what == "system":
    import policyengine_us.system as module
    gc.collect(); gc.callbacks.append(note); began = time.process_time()
    module.CountryTaxBenefitSystem(); took = time.process_time() - began
else:
    from policyengine_core.parameters import load_parameter_file
    spare = [[] for _ in range(int(what))]
    gc.collect(); gc.callbacks.append(note); began = time.process_time()
    root = load_parameter_file("/w/us-hub/fixes/ctc-related-1221/ws/repo/policyengine_us/parameters", ""); took = time.process_time() - began
print(f"PHASE {version} {what} total {took:.3f} collecting {spent[0]:.3f} full {spent[1]}", flush=True)
