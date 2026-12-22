"""One tree, one year, one flag mode: calculate every yearly variable, then December and January of the monthly ones, and save them."""
import pickle, resource, sys, time

import numpy as np
from code_lib import count_spirals, households, set_flags

out, year, mode, number, limit = sys.argv[1], int(sys.argv[2]), sys.argv[3], int(sys.argv[4]), float(sys.argv[5])
start = time.time()
import policyengine_us
from policyengine_us import Simulation
from policyengine_us.model_api import MONTH, YEAR
from policyengine_us.system import system

print("tree", policyengine_us.__file__, flush=True)
spirals = count_spirals()
simulation = Simulation(situation=households(number, 1222, year, system))
set_flags(simulation, year, mode, 1222)
print("built", round(time.time() - start), "s", simulation.populations["person"].count, "people", flush=True)
first = sys.argv[6].split(",") if len(sys.argv) > 6 and sys.argv[6] else []
SKIP = ("marginal_tax_rate", "_mtr", "mtr_", "cliff", "labor_supply", "lsr")
year_names = [n for n, v in system.variables.items() if v.definition_period == YEAR and not any(s in n for s in SKIP)]
month_names = [n for n, v in system.variables.items() if v.definition_period == MONTH and not any(s in n for s in SKIP)]
only = "only" in sys.argv[7:]
jobs = [(n, str(year)) for n in first]
if not only:
    jobs += [(n, str(year)) for n in sorted(year_names) if n not in first]
    jobs += [("msp_eligible", f"{year}-{m:02d}") for m in range(1, 13)]
    jobs += [(n, f"{year}-{m}") for m in ("12", "01") for n in sorted(month_names)]
else:
    jobs += [("msp_eligible", f"{year}-{m:02d}") for m in range(1, 13)]
results, errors, slow = {}, {}, []
for name, period in jobs:
    if time.time() - start > limit:
        errors[("TIME", period)] = f"stopped before {name}"
        break
    begin = time.time()
    try:
        array = np.asarray(simulation.calculate(name, period))
        if array.dtype == object:
            array = array.astype(str)
        results[(name, period)] = array
    except Exception as error:
        errors[(name, period)] = f"{type(error).__name__}: {str(error)[:160]}"
    took = time.time() - begin
    if took > 5:
        slow.append((round(took, 1), name, period))
meta = dict(year=year, mode=mode, spirals=spirals, errors=errors, slow=sorted(slow, reverse=True)[:20], seconds=round(time.time() - start),
            gb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 2))
people = simulation.populations["person"]
meta["state_person"] = np.asarray(simulation.calculate("state_code_str", year)).astype(str)[simulation.populations["household"].members_entity_id]
for group in ("household", "spm_unit", "tax_unit"):
    meta["index_" + group] = simulation.populations[group].members_entity_id
entities = {n: v.entity.key for n, v in system.variables.items()}
pickle.dump((results, meta, entities), open(out, "wb"))
print("done", len(results), "values,", len(errors), "errors,", meta["seconds"], "s,", meta["gb"], "GB, spirals", spirals, flush=True)
