"""Cases for a branch that a formula drops while its caller still calculates."""

import gc
import sys
import time
import tracemalloc
from weakref import ref

import numpy as np
import pytest

from policyengine_core.country_template import CountryTaxBenefitSystem, Simulation
from policyengine_core.country_template.entities import Household, Person
from policyengine_core.periods import MONTH, YEAR, period
from policyengine_core.simulations import SimulationBuilder
from policyengine_core.variables import Variable

JAN, FEB = "2022-01", "2022-02"
SITUATION = {
    "persons": {"ann": {"salary": {JAN: 4000}}, "bob": {}},
    "households": {"full": {"parents": ["ann", "bob"]}, "empty": {}},
}


def variable(name, formula=None, unit=MONTH, entity=Person):
    attributes = {
        "value_type": float,
        "entity": entity,
        "definition_period": unit,
        "label": name,
    }
    if formula is not None:
        attributes["formula"] = formula
    return type(name, (Variable,), attributes)


def build(*variables):
    system = CountryTaxBenefitSystem()
    system.add_variables(*variables)
    return Simulation(tax_benefit_system=system, situation=SITUATION)


# ---- Amounts worked out by hand -------------------------------------------


def tax_on_a_raise(person, month):
    simulation = person.simulation
    with simulation.temporary_branch("raised") as branch:
        branch.set_input("salary", month, person("salary", month) + 1000)
        raised = branch.calculate("income_tax", month)
    return raised - person("income_tax", month)


def test_only_one_person_has_a_salary():
    simulation = build(variable("raise_tax", tax_on_a_raise))
    # 15% of the 1,000 more, whatever the person had.
    np.testing.assert_allclose(
        simulation.calculate("raise_tax", JAN), [150, 150], rtol=1e-5
    )
    np.testing.assert_allclose(
        simulation.calculate("income_tax", JAN), [600, 0], rtol=1e-5
    )
    assert simulation.branches == {}


def test_yearly_variable_with_a_branch_for_each_month():
    def formula(person, year):
        total = np.zeros(person.count)
        for month in year.get_subperiods(MONTH):
            with person.simulation.temporary_branch("month") as branch:
                branch.set_input("salary", month, np.array([100.0, 200.0]))
                total += branch.calculate("income_tax", month)
        return total

    simulation = build(variable("yearly", formula, YEAR))
    np.testing.assert_allclose(simulation.calculate("yearly", 2022), [180, 360], 1e-5)


def test_eternal_input_on_a_dropped_branch():
    def formula(person, month):
        with person.simulation.temporary_branch("younger") as branch:
            branch.set_input(
                "birth",
                period("ETERNITY"),
                np.array(["2010-01-01", "2000-06-01"], dtype="datetime64[D]"),
            )
            return branch.calculate("age", month) * 1.0

    simulation = build(variable("young_age", formula))
    assert simulation.calculate("young_age", JAN).tolist() == [12, 21]
    assert simulation.calculate("age", JAN).tolist() == [52, 52]


def test_household_without_people():
    def formula(household, month):
        simulation = household.simulation
        with simulation.temporary_branch("raised") as branch:
            branch.set_input("salary", month, np.array([5000.0, 1000.0]))
            return branch.calculate("household_income", month)

    simulation = build(variable("raised_income", formula, entity=Household))
    assert simulation.calculate("raised_income", JAN).tolist() == [6000, 0]
    assert simulation.calculate("household_income", JAN).tolist() == [4000, 0]


def test_value_entered_for_one_month_stays_in_that_month():
    def formula(person, month):
        with person.simulation.temporary_branch("one_month") as branch:
            branch.set_input("salary", JAN, np.array([10.0, 20.0]))
            return branch.calculate("salary", JAN) + branch.calculate("salary", FEB)

    simulation = build(variable("two_months", formula))
    simulation.set_input("salary", FEB, np.array([7.0, 0.0]))
    assert simulation.calculate("two_months", JAN).tolist() == [17, 20]


def test_branch_with_its_own_rate():
    def formula(person, month):
        simulation = person.simulation
        with simulation.temporary_branch("rate", clone_system=True) as branch:
            branch.tax_benefit_system.parameters.taxes.income_tax_rate.update(
                start="2022-01-01", value=0.5
            )
            branch.drop_computed_arrays()
            return branch.calculate("income_tax", month)

    simulation = build(variable("half", formula))
    np.testing.assert_allclose(simulation.calculate("half", JAN), [2000, 0], 1e-6)
    np.testing.assert_allclose(simulation.calculate("income_tax", JAN), [600, 0], 1e-5)


# ---- How often a formula runs, and whether its result is kept --------------

KINDS = [
    "temporary",
    "deleted",
    "kept",
    "nested",
    "read_only",
    "clone",
    "twice",
    "alternating",
]


def outcome(kind, collect):
    calls, inner_calls = [], []

    def half(person, month):
        return person("salary", month) / 2 + 5

    def cap(person, month):
        return np.full(person.count, 10000.0)

    def capped(person, month):
        return np.minimum(person("salary", month), person("cap", month))

    def change(branch, month, amount=None):
        # Reads first, so that the input drops what was read.
        branch.calculate("capped", month)
        new = branch.calculate("half", month)
        if amount is not None:
            new = np.full(len(new), amount)
        branch.set_input("cap", month, new)
        return branch.calculate("capped", month)

    def inner(person, month):
        inner_calls.append(1)
        return person.simulation.get_branch("shared").calculate("half", month)

    def outer(person, month):
        calls.append(1)
        simulation = person.simulation
        person("cap", month)
        branch = other = None
        if kind in ("temporary", "read_only", "alternating"):
            amount = 1.0 + len(calls) % 2 if kind == "alternating" else None
            with simulation.temporary_branch("trial") as branch:
                result = change(branch, month, amount)
        elif kind == "deleted":
            branch = simulation.get_branch("trial")
            result = change(branch, month)
            del simulation.branches["trial"]
        elif kind == "kept":
            result = change(simulation.get_branch("trial"), month)
        elif kind == "nested":
            with (
                simulation.temporary_branch("trial") as branch,
                branch.temporary_branch("deeper") as other,
            ):
                result = change(other, month)
        elif kind == "clone":
            branch = simulation.get_branch("source").clone()
            result = change(branch, month)
        elif kind == "twice":
            for _ in range(2):
                with simulation.temporary_branch("trial") as branch:
                    result = change(branch, month)
        result = result + 0 * person("inner", month)
        branch = other = None
        if collect:
            gc.collect()
        return result + 0 * person("inner_again", month)

    def inner_again(person, month):
        return person("inner", month)

    simulation = build(
        variable("half", half),
        variable("cap", cap),
        variable("capped", capped),
        variable("inner", inner),
        variable("inner_again", inner_again),
        variable("outer", outer),
    )
    if kind == "read_only":
        simulation.get_branch("shared")
        simulation.make_read_only()
    value = simulation.calculate("outer", JAN).tolist()
    first = len(calls)
    stored = simulation.get_array("outer", JAN) is not None
    simulation.calculate("outer", JAN)
    return value, first, stored, len(calls) - first, len(inner_calls)


@pytest.mark.parametrize("kind", KINDS)
def test_runs_do_not_depend_on_the_collector(kind, capsys):
    plain, collected = outcome(kind, False), outcome(kind, True)
    with capsys.disabled():
        print(f"\nOUTCOME {kind} plain {plain} collected {collected}")
    if kind != "alternating":
        # Half of 4,000 plus 5 caps 4,000 at 2,005; half of nothing plus 5 is 5.
        assert plain[0] == [2005, 0]
    assert plain == collected


def test_country_clone_that_sets_an_input(capsys):
    """A subclass's clone sets an input on the copy before get_branch names it."""

    class Own(Simulation):
        def clone(self, *args, **kwargs):
            copy = super().clone(*args, **kwargs)
            copy.set_input("salary", FEB, np.array([1.0, 1.0]))
            return copy

    calls = []

    def cap(person, month):
        return np.full(person.count, 10000.0)

    def capped(person, month):
        return np.minimum(person("salary", month), person("cap", month))

    def outer(person, month):
        calls.append(1)
        person("cap", month)
        with person.simulation.temporary_branch("trial") as branch:
            branch.calculate("capped", month)
            branch.set_input("cap", month, np.array([50.0, 50.0]))
            return branch.calculate("capped", month)

    system = CountryTaxBenefitSystem()
    system.add_variables(
        variable("cap", cap), variable("capped", capped), variable("outer", outer)
    )
    simulation = Own(tax_benefit_system=system, situation=SITUATION)
    assert simulation.calculate("outer", JAN).tolist() == [50, 0]
    with capsys.disabled():
        print(
            f"\nOUTCOME country clone runs {len(calls)} stored "
            f"{simulation.get_array('outer', JAN) is not None}"
        )
    assert len(calls) <= 3


def test_simulation_put_back_after_a_failed_change(capsys):
    """policyengine-us restores vars(simulation) when subsample raises."""
    calls = []

    def from_parent(person, month):
        calls.append(1)
        return person.simulation.parent_branch.calculate("income_tax", month)

    simulation = build(variable("from_parent", from_parent))
    branch = simulation.get_branch("child")
    np.testing.assert_allclose(branch.calculate("from_parent", JAN), [600, 0], 1e-5)
    saved = vars(simulation).copy()
    simulation.drop_computed_arrays()
    vars(simulation).clear()
    vars(simulation).update(saved)
    calls.clear()
    assert branch.calculate("from_parent", FEB).tolist() == [0, 0]
    stored = branch.get_array("from_parent", FEB) is not None
    with capsys.disabled():
        print(f"\nOUTCOME put back runs {len(calls)} stored {stored}")
    assert (len(calls), stored) == (1, True)


# ---- Memory and time -------------------------------------------------------

PEOPLE, BRANCHES = 100_000, 40


@pytest.mark.parametrize("ballast", [0, 1_000_000])
@pytest.mark.parametrize("collect", [False, True])
def test_dropped_branches_alive_in_a_long_formula(ballast, collect, capsys):
    """A country model holds a million objects or more: the ballast stands for them."""
    held = [[] for _ in range(ballast)]
    alive, most = [], []

    def formula(person, month):
        total = np.zeros(person.count)
        for number in range(BRANCHES):
            with person.simulation.temporary_branch("trial") as branch:
                branch.set_input("salary", month, np.full(person.count, 1.0 * number))
                total += branch.calculate("disposable_income", month)
            alive.append(ref(branch))
            del branch
            if collect:
                gc.collect()
            most.append(sum(link() is not None for link in alive))
        return total

    system = CountryTaxBenefitSystem()
    system.add_variable(variable("many", formula))
    simulation = SimulationBuilder().build_default_simulation(system, count=PEOPLE)
    gc.collect()
    tracemalloc.start()
    before = tracemalloc.get_traced_memory()[0]
    start = time.perf_counter()
    simulation.calculate("many", JAN)
    took = time.perf_counter() - start
    peak = tracemalloc.get_traced_memory()[1] - before
    tracemalloc.stop()
    with capsys.disabled():
        print(
            f"\nMEMORY python {sys.version_info[:2]} thresholds {gc.get_threshold()}"
            f" ballast {ballast} collect {collect}: most dropped branches alive"
            f" {max(most)} of {BRANCHES}, at the end {most[-1]}, peak MB"
            f" {peak / 1e6:.0f}, s {took:.2f}"
        )
    assert len(held) == ballast
    assert max(most) < BRANCHES


def test_time_of_calculations_in_branches(capsys):
    names = [f"item_{number}" for number in range(300)]

    def item(person, month):
        return person("salary", month) + 1

    def total(person, month):
        return sum(person(name, month) for name in names)

    def from_branch(person, month):
        branch = person.simulation.get_branch("one")
        return sum(branch.calculate(name, month) for name in names)

    system = CountryTaxBenefitSystem()
    system.add_variables(
        *(variable(name, item) for name in names),
        variable("total", total),
        variable("from_branch", from_branch),
    )
    lines = []
    for depth, name in ((0, "total"), (1, "total"), (3, "total"), (0, "from_branch")):
        times = []
        for _ in range(9):
            simulation = Simulation(tax_benefit_system=system, situation=SITUATION)
            for level in range(depth):
                simulation = simulation.get_branch(f"level_{level}")
            start = time.perf_counter()
            value = simulation.calculate(name, JAN)
            times.append(time.perf_counter() - start)
            assert value.tolist() == [300 * 4001, 300]
        lines.append(f"{name} depth {depth}: {1000 * min(times):.2f} ms")
    with capsys.disabled():
        print("\nTIME " + "; ".join(lines))
