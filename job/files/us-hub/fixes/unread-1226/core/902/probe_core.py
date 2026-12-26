"""Comparisons of category arrays with single members through the outer method."""

from enum import IntEnum

import numpy as np
import pytest

from policyengine_core.country_template import CountryTaxBenefitSystem, entities
from policyengine_core.country_template.variables.housing import HousingOccupancyStatus
from policyengine_core.enums import Enum, EnumArray
from policyengine_core.periods import MONTH, period
from policyengine_core.simulations import SimulationBuilder
from policyengine_core.variables import Variable

Status = HousingOccupancyStatus


def _statuses(*names):
    return Status.encode(np.array(names))


def _values(result):
    return np.asarray(result).tolist()


@pytest.mark.parametrize("name", [item.name for item in Status])
def test_own_member_matches_by_name_in_both_orders(name):
    names = ["owner", "tenant", "homeless", "tenant"]
    expected = [given == name for given in names]
    statuses, member = _statuses(*names), Status[name]
    assert _values(np.equal.outer(statuses, member)) == expected
    assert _values(np.equal.outer(member, statuses)) == expected
    assert _values(np.not_equal.outer(statuses, member)) == [not e for e in expected]
    assert _values(np.not_equal.outer(member, statuses)) == [not e for e in expected]


def test_outer_agrees_with_equal_and_with_the_operator():
    statuses = _statuses("owner", "tenant")
    for member in Status:
        outer = np.equal.outer(statuses, member)
        plain = np.equal(statuses, member)
        assert _values(outer) == _values(plain) == _values(statuses == member)
        assert (type(outer), outer.dtype, outer.shape) == (
            type(plain),
            plain.dtype,
            plain.shape,
        )


@pytest.mark.parametrize("shape", [(0,), (2, 2), (4, 1)])
def test_shapes(shape):
    statuses = EnumArray(np.ones(shape, dtype=np.int16), Status)
    result = np.equal.outer(statuses, Status.tenant)
    assert result.shape == shape
    assert bool(np.asarray(result).all())


def test_unrelated_member_with_the_same_code_never_matches():
    class Fuel(Enum):
        gas = "Gas"
        oil = "Oil"

    class Code(IntEnum):
        FIRST = 0

    statuses = _statuses("owner", "tenant")
    for member in (Fuel.gas, Fuel.oil, Code.FIRST):
        assert _values(np.equal.outer(statuses, member)) == [False, False]
        assert _values(np.not_equal.outer(member, statuses)) == [True, True]


def test_output_array_is_filled_and_returned():
    statuses = _statuses("owner", "tenant")
    out = np.zeros(2, dtype=bool)
    assert np.equal.outer(statuses, Status.tenant, out=out) is out
    assert out.tolist() == [False, True]


def test_two_category_arrays_and_plain_codes_are_compared_as_before():
    statuses, other = _statuses("owner", "tenant"), _statuses("tenant", "owner", "owner")
    codes = np.asarray(other)
    expected = [[False, True, True], [True, False, False]]
    for right in (other, codes, codes.tolist()):
        assert _values(np.equal.outer(statuses, right)) == expected


def test_array_without_an_enum_is_unchanged():
    codes = EnumArray(np.array([0, 1], dtype=np.int16))
    assert _values(np.equal.outer(codes, 1)) == [False, True]
    assert _values(np.equal.outer(codes, Status.tenant)) == [False, False]


def test_a_formula_that_uses_outer():
    class owns_home(Variable):
        value_type = bool
        entity = entities.Household
        definition_period = MONTH
        label = "Household owns its home"

        def formula(household, when, parameters):
            status = household("housing_occupancy_status", when)
            return np.equal.outer(status, status.possible_values.owner)

    system = CountryTaxBenefitSystem()
    system.add_variable(owns_home)
    situation = {
        "persons": {"a": {}, "b": {}},
        "households": {
            "h": {
                "parents": ["a"],
                "housing_occupancy_status": {"2017-01": "owner"},
            },
            "i": {"parents": ["b"]},
        },
    }
    simulation = SimulationBuilder().build_from_dict(system, situation)
    # The second household gives nothing, and the default is a tenant.
    for simulated in (simulation, simulation.get_branch("other")):
        assert _values(simulated.calculate("owns_home", period("2017-01"))) == [
            True,
            False,
        ]
        assert _values(simulated.calculate("owns_home", period("2017-02"))) == [
            False,
            False,
        ]


def test_a_list_of_members_still_matches_nothing():
    # A limit that the change does not claim to lift. np.equal has it too.
    statuses = _statuses("owner", "tenant")
    members = [Status.owner, Status.tenant]
    assert _values(np.equal.outer(statuses, members)) == [[False, False]] * 2
    assert _values(np.equal(statuses, members)) == [False, False]


def test_mask_leaves_the_other_items_alone():
    statuses = _statuses("owner", "tenant", "tenant")
    out = np.zeros(3, dtype=bool)
    mask = np.array([True, True, False])
    np.equal.outer(statuses, Status.tenant, out=out, where=mask)
    assert out.tolist() == [False, True, False]
