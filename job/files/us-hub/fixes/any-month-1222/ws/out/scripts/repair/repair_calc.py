"""One tree, one year, one flag mode: calculate every yearly variable, then December and January of the monthly ones, and save them."""
import pickle, resource, signal, sys, time

import numpy as np
from repair_lib import count_spirals, households, set_flags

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
rules, part, parts = sys.argv[6].split(","), int(sys.argv[7]), int(sys.argv[8])
SKIP = ("marginal_tax_rate", "_mtr", "mtr_", "cliff", "labor_supply", "lsr")
wanted = sorted((n, v.definition_period) for n, v in system.variables.items() if v.definition_period in (YEAR, MONTH) and not any(s in n for s in SKIP))
jobs = [(n, str(year)) for n, unit in wanted if unit == YEAR and n not in rules]
cut = [round(len(jobs) * k / (parts - 3)) for k in range(parts - 2)]
if part == 0:  # the changed rules, then what a household ends with
    jobs = [(n, str(year)) for n in rules] + [("msp_eligible", f"{year}-{m:02d}") for m in range(1, 13)]
    jobs += [(n, str(year)) for n in ("part_d_lis", "household_net_income", "household_benefits", "household_tax", "medicaid", "snap", "tanf", "ssi", "spm_unit_net_income",
              "lifeline", "acp", "ebb", "pell_grant", "ca_cvrp", "ca_care", "ca_tanf", "ks_tanf", "nc_tanf", "liheap", "az_property_tax_credit", "dc_power", "il_ihwap", "nm_liheap", "va_eap", "medicaid_cost") if n in system.variables]
elif part <= parts - 3:
    jobs = jobs[cut[part - 1] : cut[part]]
else:  # monthly variables, in December
    monthly = [(n, f"{year}-12") for n, unit in wanted if unit == MONTH]
    half = len(monthly) // 2
    jobs = monthly[:half] if part == parts - 2 else monthly[half:]


def memory():
    return int(open("/proc/self/statm").read().split()[1]) * 4096 / 1e9


class TooLong(Exception):
    pass


def stop(*_):
    raise TooLong("over four minutes")


signal.signal(signal.SIGALRM, stop)
resource.setrlimit(resource.RLIMIT_DATA, (6_300_000_000, 6_300_000_000))  # one runaway variable fails alone
results, errors, slow = {}, {}, []
held = memory()
for name, period in jobs:
    if time.time() - start > limit:
        errors[("TIME", period)] = f"stopped before {name}"
        break
    if held > 6.2:
        errors[("MEMORY", period)] = f"stopped before {name}"
        break
    begin = time.time()
    signal.alarm(240)
    try:
        array = np.asarray(simulation.calculate(name, period))
        if array.dtype == object:
            array = array.astype(str)
        results[(name, period)] = array
    except Exception as error:
        errors[(name, period)] = f"{type(error).__name__}: {str(error)[:160]}"
        if isinstance(error, (MemoryError, TooLong)):
            print("  gave up on", name, errors[(name, period)], flush=True)
    signal.alarm(0)
    took = time.time() - begin
    now = memory()
    if now - held > 0.15:
        print(f"  {name} {period}: {held:.2f} -> {now:.2f} GB, {took:.0f} s", flush=True)
    held = now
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
print("done part", part, len(results), "values,", len(errors), "errors,", meta["seconds"], "s,", meta["gb"], "GB, spirals", spirals, flush=True)
