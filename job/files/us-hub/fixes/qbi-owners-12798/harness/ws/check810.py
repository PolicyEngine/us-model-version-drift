"""Which partly filled inputs does Core still get wrong? Joint result against each household alone."""
import datetime
import numpy as np
import policyengine_core
from importlib.metadata import version
from policyengine_core.country_template import CountryTaxBenefitSystem, Simulation
from policyengine_core.simulations import SimulationBuilder

print("core", version("policyengine-core"), datetime.date.today())
system = CountryTaxBenefitSystem()
MONTHS = [f"2026-{m:02d}" for m in range(1, 13)]


def situation(variable, inputs, person=False, extra=None):
    persons, households = {}, {}
    for i, values in enumerate(inputs):
        body = dict(extra or {})
        if values is not None:
            body[variable] = values
        persons[f"p{i}"] = body if person else {}
        households[f"h{i}"] = {"parents": [f"p{i}"], **({} if person else body)}
    return {"persons": persons, "households": households}


def read(sim, variable, period):
    value = sim.calculate(variable, period)
    return list(value.decode_to_str()) if hasattr(value, "decode_to_str") else [round(float(v), 2) for v in value]


def case(name, variable, inputs, periods, person=False, extra=None):
    build = lambda given: SimulationBuilder().build_from_entities(system, situation(variable, given, person, extra))
    together = build(inputs)
    alone = [build([one]) for one in inputs]
    joint = [read(together, variable, p) for p in periods]
    apart = [[read(a, variable, p)[0] for a in alone] for p in periods]
    print(f"\n{name}: {'SAME' if joint == apart else 'DIFFERENT'}")
    if joint != apart:
        for p, j, a in zip(periods, joint, apart):
            if j != a:
                print("  ", p, "together", j, "alone", a)


case("A flow, 810", "rent", [{"2026": 1200, "2026-06": 600}, {"2026": 1200}], MONTHS)
case("B stock, 810", "housing_occupancy_status", [{"2026": "owner", "2026-03": "tenant"}, {"2026": "owner"}], MONTHS)
case("C month, one of two, no formula", "salary", [{"2026-01": 3000}, None], MONTHS[:3], person=True)
case("D month, one of two, formula", "income_tax", [{"2026-01": 7}, None], MONTHS[:3], person=True, extra={"salary": {"2026-01": 3000}})
case("E year, one of two, formula", "housing_tax", [{"2026": 7}, None], ["2026"], extra={"accommodation_size": {"2026-01": 300}})
case("F different months, no formula", "salary", [{"2026-01": 3000, "2026-02": 100}, {"2026-01": 3000}], MONTHS[:3], person=True)
system.auto_carry_over_input_variables = True
case("G different months, inputs carry over", "salary", [{"2026-01": 3000, "2026-02": 100}, {"2026-01": 3000}], MONTHS[:4], person=True)
case("H one of two in a later month, inputs carry over", "salary", [{"2026-01": 3000, "2026-04": 100}, {"2026-01": 3000}], MONTHS[:6], person=True)

# Issue 612: does the baseline of a reform simulation read the reform's default for someone given no value?
from policyengine_core.reforms import Reform  # noqa: E402
from policyengine_core.variables import Variable  # noqa: E402


class change(Reform):
    def apply(self):
        class salary(Variable):
            default_value = 1000

        self.update_variable(salary)


given = {"persons": {"a": {"salary": {"2026-01": 3000.0}}, "b": {}}, "households": {"h": {"parents": ["a", "b"]}}}
print("\nI 612 baseline of a reform:", list(Simulation(situation=given, reform=change).baseline.calculate("salary", "2026-01")),
      "without the reform:", list(Simulation(situation=given).calculate("salary", "2026-01")))
print("DONE")
