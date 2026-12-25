"""Cases for the warning about removed dataset inputs."""

import logging

import numpy as np
import pandas as pd
import pytest

from policyengine_core.country_template import CountryTaxBenefitSystem, Microsimulation
from policyengine_core.data import Dataset
from policyengine_core.reforms import Reform

GUIDE = {"old_rent": "Use rent", "old_salary": "Use salary"}
START = "The dataset contains removed or renamed inputs that were ignored: "


class Model(CountryTaxBenefitSystem):
    removed_inputs = GUIDE


class ModelSimulation(Microsimulation):
    default_tax_benefit_system = Model


def frame(**extra):
    """Two people in two households; only the first has a salary, in January."""
    data = {
        "person_id": [0, 1],
        "person_household_id": [0, 1],
        "person_household_role": ["parent", "parent"],
        "household_weight": [1.0, 1.0],
        "salary__2017-01": [3000.0, 0.0],
        "age__2017-01": [40.0, 30.0],
        **extra,
    }
    return Dataset.from_dataframe(pd.DataFrame(data), "2017")


def arrays(tmp_path, data_format, **extra):
    data = {
        "person_id": np.array([1, 2]),
        "household_id": np.array([10, 20]),
        "person_household_id": np.array([10, 20]),
        "person_household_role": np.array(["parent", "parent"]).astype("S"),
        "household_weight": np.array([1.0, 1.0]),
        "salary": np.array([3000.0, 0.0]),
        **extra,
    }

    class Stored(Dataset):
        name = "stored"
        label = "stored"
        file_path = tmp_path / f"{data_format}.h5"
        time_period = "2017-01"

    Stored.data_format = data_format
    if data_format == Dataset.TIME_PERIOD_ARRAYS:
        data = {name: {"2017-01": values} for name, values in data.items()}
    Stored().save_dataset(data)
    return Stored


# 1. A flat file: the old column is named, nothing is copied to the replacement.
def test_flat_file_names_the_column_and_copies_nothing(caplog):
    with caplog.at_level(logging.WARNING):
        simulation = Microsimulation(
            tax_benefit_system=Model(), dataset=frame(**{"old_rent__2017-01": [900.0, 0.0]})
        )
    assert caplog.messages == [START + "old_rent__2017-01: Use rent"]
    assert simulation.calculate("rent", "2017-01").values.tolist() == [0, 0]
    # 3,000 x 15% for the first person; the second has no salary.
    assert simulation.calculate("income_tax", "2017-01").values.tolist() == pytest.approx([450, 0])
    assert simulation.calculate("income_tax", "2017-02").values.tolist() == [0, 0]


# 2. The two stored formats.
@pytest.mark.parametrize("data_format", [Dataset.ARRAYS, Dataset.TIME_PERIOD_ARRAYS])
def test_stored_formats(tmp_path, caplog, data_format):
    stored = arrays(tmp_path, data_format, old_salary=np.array([1.0, 2.0]), RAW=np.array([0.0, 0.0]))
    with caplog.at_level(logging.WARNING):
        simulation = Microsimulation(tax_benefit_system=Model(), dataset=stored)
    assert START + "old_salary: Use salary" in caplog.messages
    general = [m for m in caplog.messages if "do not match any variable" in m]
    assert len(general) == 1
    assert "contains 1 column(s)" in general[0]
    assert general[0].endswith("RAW")
    assert simulation.calculate("salary", "2017-01").values.tolist() == [3000, 0]


# 3. A reform of the country's system, given as an instance.
class NoPension(Reform):
    def apply(self):
        self.neutralize_variable("pension")


def test_reform_instance_keeps_the_guidance(caplog):
    with caplog.at_level(logging.WARNING):
        Microsimulation(
            tax_benefit_system=NoPension(Model()), dataset=frame(**{"old_rent__2017-01": [900.0, 0.0]})
        )
    assert caplog.messages == [START + "old_rent__2017-01: Use rent"]


def test_reform_instance_hides_the_name_after_ten_other_columns(caplog):
    others = {f"RAW_{i:02}": [0.0, 0.0] for i in range(12)}
    with caplog.at_level(logging.WARNING):
        Microsimulation(
            tax_benefit_system=NoPension(Model()), dataset=frame(**others, **{"old_rent__2017-01": [900.0, 0.0]})
        )
    assert any("old_rent__2017-01" in message for message in caplog.messages), caplog.messages


# 4. A reform given to the simulation, and the branch that compares with current law.
def test_reform_given_to_the_simulation(caplog):
    with caplog.at_level(logging.WARNING):
        simulation = ModelSimulation(reform=NoPension, dataset=frame(**{"old_rent__2017-01": [900.0, 0.0]}))
        branch = simulation.get_branch("other", clone_system=True)
        branch.set_input("salary", "2017-01", np.array([0.0, 1000.0]))
        assert branch.calculate("income_tax", "2017-01").values.tolist() == pytest.approx([0, 150])
        assert simulation.calculate("income_tax", "2017-01").values.tolist() == pytest.approx([450, 0])
    assert caplog.messages == [START + "old_rent__2017-01: Use rent"]


# 5. A name set on one system object, and on a clone of it.
def test_name_set_on_the_object_and_its_clone(caplog):
    system = CountryTaxBenefitSystem()
    system.removed_inputs = GUIDE
    with caplog.at_level(logging.WARNING):
        Microsimulation(tax_benefit_system=system.clone(), dataset=frame(old_salary=[1.0, 1.0]))
    assert caplog.messages == [START + "old_salary: Use salary"]


# 6. A name in the list that is still a variable loads as before, without a warning.
def test_name_that_is_still_a_variable(caplog):
    class Listed(CountryTaxBenefitSystem):
        removed_inputs = {"salary": "Use something else", "person_household_role": "Use something else"}

    with caplog.at_level(logging.WARNING):
        simulation = Microsimulation(tax_benefit_system=Listed(), dataset=frame())
    assert caplog.messages == []
    assert simulation.calculate("salary", "2017-01").values.tolist() == [3000, 0]


# 7. A country without a list gets the message it gets today.
def test_country_without_a_list(caplog):
    others = {f"RAW_{i:02}": [0.0, 0.0] for i in range(12)}
    with caplog.at_level(logging.WARNING):
        simulation = Microsimulation(tax_benefit_system=CountryTaxBenefitSystem(), dataset=frame(**others))
    assert caplog.messages == [
        "The dataset contains 12 column(s) that do not match any variable in the tax-benefit system and were ignored: "
        + ", ".join(sorted(others)[:10])
        + ", … (2 more)"
    ]
    assert simulation.calculate("salary", "2017-01").values.tolist() == [3000, 0]


# 8. A birth date (kept for all time) beside a removed column, and a yearly variable.
def test_eternal_and_yearly_variables(caplog):
    with caplog.at_level(logging.WARNING):
        simulation = Microsimulation(
            tax_benefit_system=Model(),
            dataset=frame(
                birth__ETERNITY=np.array(["1977-01-01", "1987-01-01"], dtype="datetime64[D]"),
                old_salary__2017=[1.0, 1.0],
            ),
        )
        today = Microsimulation(tax_benefit_system=CountryTaxBenefitSystem(), dataset=frame())
        assert simulation.calculate("housing_tax", "2017").values.tolist() == today.calculate("housing_tax", "2017").values.tolist()
    assert caplog.messages[0] == START + "old_salary__2017: Use salary"
