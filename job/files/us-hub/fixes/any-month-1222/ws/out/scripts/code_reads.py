"""Which variable reads which other variable, for which periods, while 160 random households are calculated."""
import json, sys

import numpy as np
from code_lib import OUT, count_spirals, households, set_flags

label, rules, year = sys.argv[1], sys.argv[2].split(","), int(sys.argv[3])
from policyengine_us import Simulation
from policyengine_us.model_api import MONTH, YEAR
from policyengine_us.system import system
from policyengine_core.simulations import Simulation as Core

spirals = count_spirals()
flags = {n for n, v in system.variables.items() if v.definition_period == MONTH and v.value_type is bool}
edges, december, ran = {}, {}, set()
original, inner = Core.calculate, Core._calculate


def calculate(self, variable_name, period=None, *args, **kwargs):
    stack = self.tracer.stack
    caller = stack[-1]["name"] if stack else ""
    if caller in rules:
        edges.setdefault(caller, set()).add((variable_name, str(period)))
    if variable_name in flags and getattr(period, "unit", None) == YEAR and caller:
        december.setdefault(caller, set()).add(variable_name)
    return original(self, variable_name, period, *args, **kwargs)


def _calculate(self, variable_name, period=None):
    ran.add((variable_name, str(period)))
    return inner(self, variable_name, period)


Core.calculate, Core._calculate = calculate, _calculate


def fresh():
    simulation = Simulation(situation=households(160, 77, year, system))
    set_flags(simulation, year, "vary", 77)
    ran.clear()
    return simulation


result = {"year": year}
simulation = fresh()
for rule in rules:
    simulation.calculate(rule, year)
result["rules_alone"] = len(ran)
alone = sorted({n for n, _ in ran})
result["computed_flags_months"] = {n: len({p for m, p in ran if m == n}) for n in ("msp_eligible", "msp_category", "msp_countable_income", "receives_ssi")}
simulation = fresh()
simulation.calculate("household_net_income", year)
result["net_income_alone"] = len(ran)
ran_net = set(ran)
for rule in rules:
    simulation.calculate(rule, year)
result["net_income_then_rules"] = len(ran)
result["msp_months_in_net_income"] = len({p for m, p in ran_net if m == "msp_eligible"})
for name in [n for n, v in system.variables.items() if v.definition_period == YEAR and "marginal_tax" not in n and "mtr" not in n and "cliff" not in n]:
    try:
        simulation.calculate(name, year)
    except Exception:
        pass
result["edges"] = {k: sorted(map(list, v)) for k, v in edges.items()}
result["december"] = {k: sorted(v) for k, v in sorted(december.items()) if system.variables[k].definition_period == YEAR}
result["spirals"] = spirals
json.dump(result, open(OUT / f"reads-{label}-{year}.json", "w"))
print(label, year, {k: v for k, v in result.items() if k not in ("edges", "december")})
