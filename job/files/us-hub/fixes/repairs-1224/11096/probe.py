"""Facts behind the documentation: entered tiers, dataset extension and stored fractions."""
import numpy as np
import pandas as pd

from policyengine_us import Microsimulation, Simulation
from policyengine_us.data import economic_assumptions as ea
from policyengine_us.data.dataset_schema import USSingleYearDataset
from policyengine_us.system import system
import policyengine_core
from importlib.metadata import version

TIER, INCOME, VALUE = "wa_pte_reported_tier", "wa_pte_reported_combined_disposable_income", "wa_pte_assessor_approved_value"
EXEMPT = "wa_pte_additional_regular_tax_exempt_assessed_value"
print("core", policyengine_core.__file__)


def situation(units, state="WA", years=(2023, 2024, 2025, 2026, 2027)):
    every = lambda value: {year: value for year in years}
    return {
        "people": {f"p{i}": {"age": every(70), "wa_pte_assessment_year_age": every(69)} for i in range(len(units))},
        "tax_units": {f"t{i}": {"members": [f"p{i}"], "wa_pte_owner_occupant": every(True), **unit} for i, unit in enumerate(units)},
        "households": {f"h{i}": {"members": [f"p{i}"], "state_code": every(state), "county_fips": every("53033")} for i in range(len(units))},
    }


def show(label, units, years, **kwargs):
    simulation = Simulation(situation=situation(units, **kwargs), tax_benefit_system=system)
    for year in years:
        print(label, year, "tier", simulation.calculate(TIER, year).tolist(), "exempt", simulation.calculate(EXEMPT, year).tolist())


full = {INCOME: {2025: 25_000}, VALUE: {2025: 200_000}}
show("both report, no tier entered", [full, full], [2025])
show("first enters a tier, second only reports", [{TIER: {2025: 1}, VALUE: {2025: 200_000}}, full], [2025])
show("tier 1 over income of 90,000", [{TIER: {2025: 1}, INCOME: {2025: 90_000}, VALUE: {2025: 200_000}}], [2025])
values = {VALUE: {year: 200_000 for year in range(2023, 2028)}}
show("tier entered each year", [{TIER: {year: 1 for year in range(2023, 2028)}, **values}], range(2023, 2028))
show("tier entered 2024 only", [{TIER: {2024: 1}, **values}], range(2024, 2027))
show("tier entered 2024 only, computed backwards", [{TIER: {2024: 1}, **values}], (2026, 2025, 2024))
show("tier entered for the span 2024-2025", [{TIER: {"year:2024:2": 1}, **values}], range(2024, 2027))
show("tier entered outside Washington", [{TIER: {2025: 1}, VALUE: {2025: 200_000}}], [2025], state="OR")
show("tier entered, no age, ownership or county", [{TIER: {2025: 1}, VALUE: {2025: 200_000}, "wa_pte_owner_occupant": {2025: False}}], [2025])

branching = Simulation(situation=situation([{TIER: {2024: 1}, **values}]), tax_benefit_system=system)
branch = branching.get_branch("later")
print("branch of a 2024 tier entry, 2025 tier", branch.calculate(TIER, 2025).tolist())

for income in (59_999.999, 60_000.001, 60_000.0019, 60_000.003, 60_000.01, 72_000.003, 72_000.01, 84_000.01):
    simulation = Simulation(situation=situation([{INCOME: {2025: income}, VALUE: {2025: 200_000}}]), tax_benefit_system=system)
    print("income", income, "stored", float(simulation.calculate(INCOME, 2025)[0]), "tier", simulation.calculate(TIER, 2025).tolist(), "exempt", simulation.calculate(EXEMPT, 2025).tolist())


def dataset():
    return USSingleYearDataset(
        person=pd.DataFrame({"person_id": [1], "person_household_id": [1], "person_tax_unit_id": [1], "person_spm_unit_id": [1], "person_family_id": [1], "person_marital_unit_id": [1], "age": [70], "person_weight": [1.0]}),
        household=pd.DataFrame({"household_id": [1], "household_weight": [1.0], "state_fips": [53], "county_fips": ["53033"]}),
        tax_unit=pd.DataFrame({"tax_unit_id": [1], TIER: [1], VALUE: [200_000.0], "wa_pte_owner_occupant": [True]}),
        spm_unit=pd.DataFrame({"spm_unit_id": [1]}), family=pd.DataFrame({"family_id": [1]}), marital_unit=pd.DataFrame({"marital_unit_id": [1]}), time_period=2024)


now = ea._EXACT_YEAR_TAX_UNIT_INPUTS
for label, names in (("before", tuple(n for n in now if n != TIER)), ("after", now)):
    ea._EXACT_YEAR_TAX_UNIT_INPUTS = names
    try:
        simulation = Microsimulation(dataset=dataset(), dataset_end_year=2026)
        print("dataset", label, "tier", {y: np.asarray(simulation.calculate(TIER, y)).tolist() for y in (2024, 2025, 2026)},
              "exempt", {y: np.asarray(simulation.calculate(EXEMPT, y)).tolist() for y in (2024, 2025, 2026)})
        simulation = Microsimulation(dataset=dataset(), dataset_end_year=2026)
        simulation.set_input(VALUE, 2025, np.array([200_000.0]))
        print("dataset", label, "with a 2025 valuation entered: exempt 2025", np.asarray(simulation.calculate(EXEMPT, 2025)).tolist())
    except Exception as error:
        print("dataset", label, type(error).__name__, str(error)[:600])
