"""Cases for people whom no household lists, and for missing group IDs."""

from datetime import date

import numpy as np
import pytest

from policyengine_core.country_template import CountryTaxBenefitSystem, entities
from policyengine_core.holders import (
    set_input_dispatch_by_period,
    set_input_divide_by_period,
)
from policyengine_core.periods import ETERNITY, MONTH, YEAR, period
from policyengine_core.reforms import Reform
from policyengine_core.simulations import SimulationBuilder
from policyengine_core.simulations.simulation_builder import group_positions
from policyengine_core.variables import Variable


def _variable(name, value_type, when, **attributes):
    return type(
        name,
        (Variable,),
        {
            "value_type": value_type,
            "entity": entities.Household,
            "definition_period": when,
            "label": name,
            **attributes,
        },
    )


@pytest.fixture
def system():
    made = CountryTaxBenefitSystem()
    made.add_variables(
        _variable("gets_help", bool, YEAR),
        _variable("pays_rent", bool, YEAR, default_value=True),
        _variable("moved_in", date, YEAR, default_value=date(1980, 1, 1)),
        _variable("rooms", int, ETERNITY),
        _variable("amount", float, MONTH, set_input=set_input_divide_by_period),
        _variable("spread", float, MONTH, set_input=set_input_dispatch_by_period),
        _variable(
            "bill", float, MONTH, default_value=7, set_input=set_input_divide_by_period
        ),
        _variable(
            "yearly", float, YEAR, default_value=5, set_input=set_input_divide_by_period
        ),
    )
    return made


def _build(system, households, people="ab", builder=None, **extra):
    return (builder or SimulationBuilder()).build_from_dict(
        system, {"persons": {p: {} for p in people}, "households": households, **extra}
    )


def _read(simulation, name, when):
    return np.asarray(simulation.calculate(name, period(when))).tolist()


# What the title promises, for the value types the change skips.
@pytest.mark.parametrize(
    ("name", "given", "expected"),
    [
        ("gets_help", True, [True, False]),
        ("pays_rent", False, [False, True]),
        ("moved_in", "2001-01-01", [date(2001, 1, 1), date(1980, 1, 1)]),
    ],
)
def test_created_household_gets_own_flag_and_date(system, name, given, expected):
    home = {"parents": ["a"], name: {"2017": given}}
    assert _read(_build(system, {"home": home}), name, "2017") == expected


@pytest.mark.parametrize(
    ("name", "given", "expected"),
    [("gets_help", True, [True, False, False]), ("yearly", 9, [9, 5, 5])],
)
def test_two_declared_and_one_created(system, name, given, expected):
    homes = {"h": {"parents": ["a"], name: {"2017": given}}, "i": {"parents": ["b"]}}
    assert _read(_build(system, homes, "abc"), name, "2017") == expected


def test_created_household_is_not_half_a_copy(system):
    home = {"parents": ["a"], "gets_help": {"2017": True}, "yearly": {"2017": 9}}
    simulation = _build(system, {"home": home})
    copied = [
        _read(simulation, "gets_help", "2017")[1],
        _read(simulation, "yearly", "2017")[1] == 9,
    ]
    assert copied in ([True, True], [False, False])


# One household gives the year and one a month.
@pytest.mark.parametrize("people", ["ab", "abc"], ids=["all-listed", "one-left-out"])
@pytest.mark.parametrize(
    ("name", "default"), [("amount", 0), ("bill", 7)], ids=["zero", "seven"]
)
def test_year_beside_month(system, name, default, people):
    homes = {
        "h": {"parents": ["a"], name: {"2017": 120}},
        "i": {"parents": ["b"], name: {"2017-01": 10}},
    }
    simulation = _build(system, homes, people)
    rest = [default] * (len(people) - 2)
    january = _read(simulation, name, "2017-01")
    february = _read(simulation, name, "2017-02")
    print(name, people, january, february)
    assert january == pytest.approx([10, 10, *rest])
    assert february == pytest.approx([10, default, *rest])


def test_yearly_variable_given_for_two_years(system):
    home = {"parents": ["a"], "yearly": {"year:2017:2": 20}}
    simulation = _build(system, {"home": home})
    assert _read(simulation, "yearly", "2017") == [10, 5]
    assert _read(simulation, "yearly", "2018") == [10, 5]


def test_eternal_monthly_and_dispatched(system):
    home = {
        "parents": ["a"],
        "rooms": {"ETERNITY": 3},
        "rent": {"2017-01": 1000},
        "spread": {"2017": 4},
    }
    simulation = _build(system, {"home": home})
    assert _read(simulation, "rooms", "2017-01") == [3, 0]
    assert _read(simulation, "rent", "2017-01") == [1000, 0]
    assert _read(simulation, "rent", "2017-02") == [0, 0]
    assert _read(simulation, "spread", "2017-05") == [4, 0]


def test_empty_household_beside_a_created_one(system):
    homes = {"h": {"parents": ["a"], "rent": {"2017-01": 1000}}, "empty": {}}
    simulation = _build(system, homes)
    assert _read(simulation, "rent", "2017-01") == [1000, 0, 0]
    household = simulation.populations["household"]
    assert household.members_entity_id.tolist() == [0, 2]


def test_formula_reform_and_branch(system):
    class double_rate(Reform):
        def apply(self):
            def change(parameters):
                parameters.taxes.housing_tax.rate.update(period="2017", value=20)
                return parameters

            self.modify_parameters(change)

    home = {"parents": ["a"], "accommodation_size": {"2017-01": 100}}
    # 100 * 10 = 1,000, and the minimum of 200 for no size. A rate of 20 doubles
    # the first and leaves the second.
    simulation = _build(system, {"home": home})
    assert _read(simulation, "housing_tax", "2017") == [1000, 200]
    branch = simulation.get_branch("other")
    assert _read(branch, "accommodation_size", "2017-01") == [100, 0]
    assert _read(_build(double_rate(system), {"home": home}), "housing_tax", "2017") == [
        2000,
        200,
    ]


def test_axis_leaves_the_created_household_alone(system):
    axis = {"name": "rent", "period": "2017-01", "min": 100, "max": 200, "count": 2}
    home = {"parents": ["a"], "rent": {"2017-01": 300}}
    simulation = _build(system, {"home": home}, axes=[[axis]])
    assert _read(simulation, "rent", "2017-01") == [100, 0, 200, 0]


def test_builder_used_twice(system):
    builder = SimulationBuilder()
    home = {"parents": ["a"], "rent": {"2017-01": 1000}}
    for _ in range(2):
        simulation = _build(system, {"home": home}, builder=builder)
        assert _read(simulation, "rent", "2017-01") == [1000, 0]


# The changelog says that missing memberships are rejected.
@pytest.mark.parametrize("missing", [float("nan"), None], ids=["nan", "none"])
def test_missing_membership_is_rejected(missing):
    ids = np.array([missing, 1], dtype=object)
    with pytest.raises(ValueError, match="not declared"):
        group_positions(ids, ids.copy())
