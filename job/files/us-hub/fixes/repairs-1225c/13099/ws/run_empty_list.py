import copy, os, sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CASES = os.path.join(HERE, "repo/policyengine_us/tests/policy/baseline/gov/usda/snap/snap_region.yaml")
import policyengine_core, policyengine_us
from policyengine_core.reforms import Reform
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem, Simulation
from policyengine_us.model_api import Variable
from policyengine_us.variables.gov.usda.snap.snap_region import SNAPRegion

print("core", policyengine_core.__file__, flush=True)


class main_region(Reform):
    """The region formula on main, which has no entry for Puerto Rico."""

    def apply(self):
        class snap_region(Variable):
            def formula(household, period):
                state_group = household("state_group", period)
                mapped_values = (
                    pd.Series(state_group.decode_to_str())
                    .map({"AK": SNAPRegion.AK_URBAN, **{k: v for k, v in SNAPRegion._member_map_.items()}})
                    .values
                )
                return SNAPRegion.encode(mapped_values)

        self.update_variable(snap_region)


OLD = CountryTaxBenefitSystem(reform=main_region)
NEW = CountryTaxBenefitSystem()
for instant in ["1982-06-30", "1982-07-01", "2026-01-01"]:
    print("LIST", instant, list(NEW.parameters(instant).gov.usda.snap.eligibility.block_grant_states), flush=True)

print("PART 1: the two new cases with an empty list. Both must fail.", flush=True)
one = run_tests(CountryTaxBenefitSystem(), [os.path.join(HERE, "empty_list.yaml")], {"verbose": False})
print("PART 1 exit", int(one), flush=True)
print("PART 2: snap_region.yaml as committed. All must pass.", flush=True)
two = run_tests(CountryTaxBenefitSystem(), [CASES], {"verbose": False})
print("PART 2 exit", int(two), flush=True)
print("PART 3: snap_region.yaml with main's region formula. The Puerto Rico cases that calculate SNAP must stop.", flush=True)
three = run_tests(CountryTaxBenefitSystem(reform=main_region), [CASES], {"verbose": False})
print("PART 3 exit", int(three), flush=True)

Y = 2026
family = {
    "people": {"parent": {"age": {Y: 35}}, "child": {"age": {Y: 8}}},
    "spm_units": {"unit": {"members": ["parent", "child"], "takes_up_snap_if_eligible": {Y: True}}},
    "households": {"home": {"members": ["parent", "child"], "state_code": {Y: "PR"}}},
}
person = {
    "people": {"person": {"age": {Y: 70}, "receives_ssi": {"2026-01": True}}},
    "spm_units": {"unit": {"members": ["person"], "takes_up_snap_if_eligible": {Y: True}}},
    "households": {"home": {"members": ["person"], "state_code": {Y: "PR"}}},
}
empty = Reform.from_dict({"gov.usda.snap.eligibility.block_grant_states": {"2015-01-01.2100-12-31": []}}, country_id="us")
print("PART 4: main's region formula, this change, and this change with an empty list", flush=True)
for label, situation in [("family without income", family), ("person who reports SSI", person)]:
    for variable, period in [("meets_snap_gross_income_test", "2026-01"), ("meets_snap_net_income_test", "2026-01"), ("meets_snap_categorical_eligibility", "2026-01"), ("is_snap_eligible", "2026-01"), ("snap", "2026-01"), ("snap", 2026)]:
        for name, make in [
            ("before", lambda: Simulation(situation=copy.deepcopy(situation), tax_benefit_system=OLD)),
            ("after ", lambda: Simulation(situation=copy.deepcopy(situation))),
            ("empty ", lambda: Simulation(situation=copy.deepcopy(situation), reform=empty)),
        ]:
            try:
                got = np.round(np.asarray(make().calculate(variable, period), dtype=float), 2).tolist()
            except Exception as error:
                got = "RAISES " + type(error).__name__ + " " + str(error)[:90].replace("\n", " ")
            print("  ", name, label, variable, period, got, flush=True)
