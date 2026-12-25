"""Cases for the warning when a chain of earlier periods stops short of an input."""

import warnings

import numpy as np
import pytest

from policyengine_core import periods
from policyengine_core.country_template import CountryTaxBenefitSystem, entities
from policyengine_core.simulations import Simulation, SimulationBuilder
from policyengine_core.variables import Variable
from tests.core.test_cycles import Deposit, variable5, variable6


class twice_deposit(Variable):
    value_type = int
    entity = entities.Person
    definition_period = periods.YEAR
    label = "Twice the deposit"

    def formula(person, period):
        return 2 * person("Deposit", period)


class savings(Variable):
    value_type = float
    entity = entities.Person
    definition_period = periods.MONTH
    label = "Monthly savings"

    def formula(person, period):
        return person("savings", period.last_month) + 1


class household_deposit(Variable):
    value_type = int
    entity = entities.Household
    definition_period = periods.YEAR
    label = "Deposits in a household"

    def formula(household, period):
        return household.sum(household.members("Deposit", period))


def system():
    built = CountryTaxBenefitSystem()
    built.add_variables(Deposit, twice_deposit, savings, household_deposit, variable5, variable6)
    return built


def two_people(tax_benefit_system):
    """One person in the first household, none in the second, one in the third."""
    builder = SimulationBuilder()
    builder.create_entities(tax_benefit_system)
    builder.declare_person_entity("person", ["a", "b"])
    home = builder.declare_entity("household", ["first", "empty", "third"])
    builder.join_with_persons(home, np.array(["first", "third"]), np.array(["first_parent", "first_parent"]))
    return builder.build(tax_benefit_system)


def ask(simulation, name, period):
    """The value, and the texts of the limit warnings."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        value = simulation.calculate(name, period)
    return value.tolist(), [str(w.message) for w in caught if type(w.message).__name__ == "SpiralLimitWarning"]


# 1. Two people, one with an input (0 for the other); a household with nobody in it.
def test_two_people_and_an_empty_household():
    simulation = two_people(system())
    simulation.set_input("Deposit", "2020", np.array([500, 0]))
    value, texts = ask(simulation, "household_deposit", "2035")
    assert value == [10, 0, 10]
    assert len(texts) == 1
    assert "2020" in texts[0]
    assert "2025" in texts[0]
    simulation = two_people(system())
    simulation.max_spiral_loops = 20
    simulation.set_input("Deposit", "2020", np.array([500, 0]))
    assert ask(simulation, "household_deposit", "2035") == ([515, 0, 15], [])


# 2. A monthly variable with a value for one month.
def test_monthly_variable():
    simulation = two_people(system())
    simulation.set_input("savings", "2020-01", np.array([100.0, 0.0]))
    # Ten steps back from 2020-11 reach January: the input is found.
    assert ask(simulation, "savings", "2020-11") == ([110, 10], [])
    simulation = two_people(system())
    simulation.set_input("savings", "2020-01", np.array([100.0, 0.0]))
    value, texts = ask(simulation, "savings", "2020-12")
    assert value == [10, 10]
    assert len(texts) == 1
    assert "2020-02" in texts[0]
    assert "2020-01" in texts[0]


# 3. The exact edge for a yearly variable: ten steps reach the input, eleven don't.
@pytest.mark.parametrize(("year", "expected", "count"), [("2034", 510, 0), ("2035", 10, 1)])
def test_the_edge(year, expected, count):
    simulation = two_people(system())
    simulation.set_input("Deposit", "2024", np.array([500, 500]))
    value, texts = ask(simulation, "Deposit", year)
    assert value == [expected, expected]
    assert len(texts) == count


# 4. A branch reads its parent's input and its own.
def test_branch_reads_the_parents_input():
    simulation = two_people(system())
    simulation.set_input("Deposit", "2010", np.array([500, 0]))
    branch = simulation.get_branch("other")
    value, texts = ask(branch, "Deposit", "2035")
    assert value == [10, 10]
    assert len(texts) == 1
    assert "2010" in texts[0]
    # A sibling warns too, and the first branch stays quiet the second time.
    assert len(ask(simulation.get_branch("second"), "Deposit", "2035")[1]) == 1
    assert ask(branch, "Deposit", "2040")[1] == []


# 5. An input that only a branch holds: the parent has no input and says nothing.
def test_input_in_a_branch_only():
    simulation = two_people(system())
    simulation.get_branch("other").set_input("Deposit", "2010", np.array([500, 0]))
    assert ask(simulation, "Deposit", "2035") == ([10, 10], [])


# 6. A value calculated before is not an input.
def test_calculated_value_is_not_an_input():
    simulation = two_people(system())
    simulation.calculate("Deposit", "2012")
    assert ask(simulation, "Deposit", "2035")[1] == []


# 7. The limit raised, but not enough.
def test_limit_raised_too_little_warns_again():
    simulation = two_people(system())
    simulation.set_input("Deposit", "2010", np.array([50000, 50000]))
    assert len(ask(simulation, "Deposit", "2035")[1]) == 1
    simulation.max_spiral_loops = 20
    value, texts = ask(simulation, "Deposit", "2035")
    assert value == [20, 20]
    assert len(texts) == 1


# 8. The limit raised after a calculation: what read the variable keeps the wrong value.
def test_reader_after_the_limit_is_raised():
    simulation = two_people(system())
    simulation.set_input("Deposit", "2024", np.array([50000, 50000]))
    value, texts = ask(simulation, "twice_deposit", "2035")
    assert value == [20, 20]
    assert len(texts) == 1
    simulation.max_spiral_loops = 20
    assert ask(simulation, "twice_deposit", "2035")[0] == [100022, 100022]


# 9. Warnings turned into errors: the same request fails both times.
def test_warning_as_an_error_fails_both_times():
    simulation = two_people(system())
    simulation.set_input("Deposit", "2020", np.array([500, 0]))
    failures = 0
    for _ in range(2):
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            try:
                simulation.calculate("Deposit", "2035")
            except UserWarning:
                failures += 1
    assert failures == 2


# 10. A reform of the variable, and an eternal input beside it.
def test_reform_and_eternal_input():
    from policyengine_core.reforms import Reform

    class Doubles(Variable):
        value_type = int
        entity = entities.Person
        definition_period = periods.YEAR
        label = "Deposit"

        def formula(person, period):
            return 2 * person("Deposit", period.last_year) + 1

    Doubles.__name__ = "Deposit"

    class Change(Reform):
        def apply(self):
            self.update_variable(Doubles)

    simulation = two_people(Change(system()))
    simulation.set_input("birth", periods.ETERNITY, np.array(["1980-01-01", "1990-01-01"], dtype="datetime64[D]"))
    simulation.set_input("Deposit", "2020", np.array([1, 0]))
    value, texts = ask(simulation, "Deposit", "2023")
    # 1 -> 3 -> 7 -> 15, and 0 -> 1 -> 3 -> 7.
    assert (value, texts) == ([15, 7], [])
    value, texts = ask(two_people_with(Change(system()), "2010"), "Deposit", "2023")
    # From nothing in 2013, ten doublings plus one: 2**10 - 1.
    assert value == [1023, 1023]
    assert len(texts) == 1


def two_people_with(tax_benefit_system, year):
    simulation = two_people(tax_benefit_system)
    simulation.set_input("Deposit", year, np.array([1, 0]))
    return simulation


# 11. Recorded dependencies: the check reads the list of inputs inside the calculation.
def test_recording_gives_the_same_values():
    simulation = two_people(system())
    simulation.set_input("Deposit", "2020", np.array([500, 0]))
    with simulation.record_dependencies() as record:
        value, _ = ask(simulation, "Deposit", "2035")
    assert value == [10, 10]
    assert record is not None


# 12. Two variables that read each other, with an input on one only.
def test_two_variables_that_read_each_other():
    simulation = two_people(system())
    simulation.max_spiral_loops = 1
    simulation.set_input("variable6", "2024-01", np.array([100, 100]))
    value, texts = ask(simulation, "variable5", "2025-02")
    print("variable5 2025-02", value, texts)
    assert len(texts) == 1


def test_a_simulation_object_is_still_released():
    import gc
    import weakref

    simulation = two_people(system())
    simulation.set_input("Deposit", "2020", np.array([500, 0]))
    ask(simulation, "Deposit", "2035")
    alive = weakref.ref(simulation)
    del simulation
    gc.collect()
    assert alive() is None
