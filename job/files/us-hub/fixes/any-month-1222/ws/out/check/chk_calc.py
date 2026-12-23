"""One tree and one year: every requested mode, every variable downstream of a changed rule, saved to a file."""
import gc, pickle, re, resource, signal, sys, time

import numpy as np
from chk_lib import FLAGS, RULES, households, set_flags

out, year, modes, count, seed, scope = sys.argv[1], int(sys.argv[2]), sys.argv[3].split(","), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
import policyengine_us
from policyengine_us import Simulation
from policyengine_us.model_api import MONTH, REPO as PACKAGE, YEAR
from policyengine_us.system import system
from policyengine_core.simulations.simulation import Simulation as Core

print(policyengine_us.__file__, flush=True)
loops, december = {}, set()
spiral = Core.invalidate_spiral_variables
Core.invalidate_spiral_variables = lambda self, name: (loops.__setitem__(name, loops.get(name, 0) + 1), spiral(self, name))[1]
flags = {n for n, v in system.variables.items() if v.definition_period == MONTH and v.value_type is bool}
calculate = Core.calculate


def watched(self, name, period=None, *args, **kwargs):
    if name in flags and period is not None and getattr(period, "unit", None) == "year":
        stack = getattr(self.tracer, "stack", None) or []
        if stack:
            december.add((stack[-1]["name"], name))
    return calculate(self, name, period, *args, **kwargs)


Core.calculate = watched
rules = [r for group in RULES.values() for r in group]
words = {}
for path in (PACKAGE / "variables").rglob("*.py"):
    words[path.stem] = set(re.findall(r"\w+", path.read_text()))
lists = {}
for path in (PACKAGE / "parameters").rglob("*.yaml"):
    names = set(re.findall(r"^\s+- (\w+)", path.read_text(), re.M)) & set(system.variables)
    if names:
        lists[path.stem] = lists.get(path.stem, set()) | names
readers = set(rules)
while True:
    more = {n for n, w in words.items() if n in system.variables and n not in readers and (w & readers or any(k in w and v & readers for k, v in lists.items() if k in w))}
    if not more:
        break
    readers |= more
skip = re.compile(r"marginal_tax_rate|_mtr|mtr_|cliff|labor_supply|lsr|_response|behavioral|_if_|without_|_with_|revenue|_change$")
wanted = sorted(n for n in (readers if scope == "down" else system.variables) if not skip.search(n) and system.variables[n].definition_period in (YEAR, MONTH))
print(len(readers), "variables can read a changed rule;", len(wanted), "to calculate", flush=True)


class TooLong(Exception):
    pass


def stop(*_):
    raise TooLong()


signal.signal(signal.SIGALRM, stop)
resource.setrlimit(resource.RLIMIT_DATA, (6_000_000_000, 6_000_000_000))
situation = households(count, seed, year)
saved = {}
for mode in modes:
    begin, loops_before, results, errors = time.time(), dict(loops), {}, {}
    simulation = Simulation(situation=situation)
    set_flags(simulation, year, mode, seed)
    for name in rules + ["part_d_lis", "household_net_income"] + wanted + ["ssi", "snap", "tanf", "wic", "msp_eligible"]:
        periods = [str(year)] + ([f"{year}-01", f"{year}-06"] if system.variables[name].definition_period == MONTH else [])
        for period in periods:
            if (name, period) in results:
                continue
            signal.alarm(150)
            tick = time.time()
            try:
                array = np.asarray(simulation.calculate(name, period))
                results[(name, period)] = array.astype(str) if array.dtype == object else array.copy()
                if time.time() - tick > 20:
                    print("  slow", name, period, round(time.time() - tick), "s", flush=True)
            except BaseException as error:
                errors[(name, period)] = f"{type(error).__name__}: {str(error)[:120]}"
            signal.alarm(0)
    msp = np.array([simulation.calculate("msp_eligible", f"{year}-{m:02d}") for m in range(1, 13)])
    results[("MSP months", str(year))] = msp.sum(axis=0)
    for name in ("ssi", "snap", "wic"):
        results[(name + " months", str(year))] = np.array([simulation.calculate(name, f"{year}-{m:02d}") > 0 for m in range(1, 13)]).sum(axis=0)
    home = simulation.populations["household"].members_entity_id
    results[("STATE", "")] = np.asarray(simulation.calculate("state_code_str", year)).astype(str)[home]
    results[("SPM", "")] = simulation.populations["spm_unit"].members_entity_id
    results[("HOME", "")] = home
    results[("TAX", "")] = simulation.populations["tax_unit"].members_entity_id
    saved[mode] = (results, errors, {k: v - loops_before.get(k, 0) for k, v in loops.items() if v != loops_before.get(k, 0)})
    print(mode, simulation.populations["person"].count, "people", len(results), "values", len(errors), "errors", list(errors.items())[:4], "loops", saved[mode][2],
          round(time.time() - begin), "s", round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 1), "GB", flush=True)
    del simulation
    gc.collect()
pickle.dump((saved, {n: v.entity.key for n, v in system.variables.items()}, sorted(december)), open(out, "wb"))
