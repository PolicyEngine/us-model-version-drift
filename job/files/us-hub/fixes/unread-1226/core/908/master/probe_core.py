"""Small cases about replacing an input on a simulation that has calculated already."""

import json
import pathlib
import subprocess
import sys

import numpy as np
import pytest

import policyengine_core
from policyengine_core import periods
from policyengine_core.country_template import Simulation
from policyengine_core.experimental import MemoryConfig
from policyengine_core.simulations import SimulationBuilder
from tests.core.test_current_law_reads import (
    MONTH_PERIOD,
    MONTHLY_SALARY,
    OTHER_MONTHLY_SALARY,
    _clone_announced_as_a_branch,
    _declared_simulation,
)
from tests.fixtures import branch_input_invalidation as fixture

JANUARY = periods.period("2022-01")
FEBRUARY = periods.period("2022-02")


def near(first, second):
    np.testing.assert_allclose(np.asarray(first), np.asarray(second), rtol=1e-6)


def two_people(january=(3000, 1000), february=(3000, 1000)):
    return Simulation(
        situation={
            "persons": {
                name: {"salary": {"2022-01": january[i], "2022-02": february[i]}}
                for i, name in enumerate(("a", "b"))
            },
            "households": {"h1": {"parents": ["a"]}, "h2": {"parents": ["b"]}},
        }
    )


# ----- ordinary replacements ----- #


def test_01_two_people_one_changes_one_month():
    simulation = two_people()
    before = np.asarray(simulation.calculate("income_tax", FEBRUARY)).copy()
    simulation.calculate("income_tax", JANUARY)
    simulation.calculate("total_taxes", JANUARY)
    simulation.set_input("salary", JANUARY, [2000, 1000])
    near(simulation.calculate("income_tax", JANUARY), [300, 150])
    near(simulation.calculate("income_tax", FEBRUARY), before)
    near(
        simulation.calculate("total_taxes", JANUARY),
        two_people((2000, 1000)).calculate("total_taxes", JANUARY),
    )


def test_02_every_kind_of_variable_against_a_new_simulation():
    names = [variable.__name__ for variable in fixture.SYNTHETIC_VARIABLES]
    changes = {
        ("p_a", "2013"): [1.0, 2.0, 3.0],
        ("p_up", "2012"): [10.0, 20.0, 30.0],
        ("p_m", "2013-04"): [100.0, 0.0, 5.0],
        ("p_switch", "2014"): [1.0, 1.0, 0.0],
        ("p_sum", "2013"): [500.0, 0.0, 1.0],
    }
    wrong = []
    for key, values in changes.items():
        changed = fixture.synthetic_simulation(fixture.ROOT_INPUTS)
        fresh = fixture.synthetic_simulation({**fixture.ROOT_INPUTS, key: values})
        wanted = [
            (name, period)
            for name in names
            for period in (
                fixture.YEARS if name not in ("p_m", "p_month") else ["2013-04", "2014-04"]
            )
        ]
        for name, period in wanted:
            changed.calculate(name, period)
        changed.set_input(key[0], key[1], np.asarray(values))
        for name, period in wanted:
            left = np.asarray(changed.calculate(name, period))
            right = np.asarray(fresh.calculate(name, period))
            if not np.allclose(left, right, rtol=1e-6):
                wrong.append((key, name, period, left.tolist(), right.tolist()))
    assert wrong == []


def test_03_eternal_input_and_age():
    simulation = Simulation(
        situation={"persons": {"a": {"birth": {"ETERNITY": "1980-01-01"}}, "b": {}}}
    )
    assert np.asarray(simulation.calculate("age", JANUARY)).tolist() == [42, 52]
    simulation.set_input(
        "birth", "ETERNITY", np.array(["1990-01-01", "1970-01-01"], dtype="datetime64[D]")
    )
    assert np.asarray(simulation.calculate("age", JANUARY)).tolist() == [32, 52]


def test_04_empty_household():
    simulation = Simulation(
        situation={
            "persons": {"a": {"salary": {"2022-01": 3000}}},
            "households": {"h1": {"parents": ["a"]}, "h2": {"parents": []}},
        }
    )
    simulation.calculate("total_taxes", JANUARY)
    simulation.set_input("salary", JANUARY, [2000])
    fresh = Simulation(
        situation={
            "persons": {"a": {"salary": {"2022-01": 2000}}},
            "households": {"h1": {"parents": ["a"]}, "h2": {"parents": []}},
        }
    )
    near(
        simulation.calculate("total_taxes", JANUARY),
        fresh.calculate("total_taxes", JANUARY),
    )


def test_05_disk_storage():
    config = MemoryConfig(max_memory_occupation=0)
    simulation = fixture.synthetic_simulation(fixture.ROOT_INPUTS, memory_config=config)
    simulation.calculate("p_prod", "2013")
    simulation.set_input("p_a", "2013", np.array([1.0, 2.0, 3.0]))
    fresh = fixture.synthetic_simulation(
        {**fixture.ROOT_INPUTS, ("p_a", "2013"): [1.0, 2.0, 3.0]}
    )
    near(simulation.calculate("p_prod", "2013"), fresh.calculate("p_prod", "2013"))


def test_06_input_after_a_reform():
    simulation = two_people()
    simulation.calculate("income_tax", JANUARY)
    simulation.apply_reform({"taxes.income_tax_rate": {"2022-01-01": 0.3}})
    near(simulation.calculate("income_tax", JANUARY), [900, 300])
    simulation.set_input("salary", JANUARY, [2000, 1000])
    near(simulation.calculate("income_tax", JANUARY), [600, 300])


# ----- a branch that a formula keeps, and the current-law copy ----- #


def test_07_branch_a_formula_keeps():
    simulation = fixture.branching_simulation(earn=(10.0, 20.0, 30.0))
    simulation.calculate("from_persistent_branch", "2020")
    simulation.set_input("earn", "2020", np.array([100.0, 200.0, 300.0]))
    fresh = fixture.branching_simulation(earn=(100.0, 200.0, 300.0))
    near(
        simulation.calculate("from_persistent_branch", "2020"),
        fresh.calculate("from_persistent_branch", "2020"),
    )


def test_08_choice_made_in_kept_branches():
    """A filer takes the larger of two deductions, compared in branches that stay."""

    def deduction(person, period):
        return np.where(person("takes_actual", period) > 0, person("gifts", period), 10.0)

    def takes_actual(person, period):
        amounts = []
        for flag in (1.0, 0.0):
            name = f"takes_actual_{flag}"
            branch = person.simulation.get_branch(name)
            if not getattr(branch, "is_ready", False):
                branch.set_input("takes_actual", period, np.full(person.count, flag))
                branch.is_ready = True
            amounts.append(branch.calculate("owed", period))
        return (amounts[0] < amounts[1]) * 1.0

    system = fixture._one_person_system(
        fixture._yearly_variable("wages"),
        fixture._yearly_variable("gifts"),
        fixture._yearly_variable("takes_actual", takes_actual),
        fixture._yearly_variable("deduction", deduction),
        fixture._yearly_variable(
            "owed",
            lambda person, period: (person("wages", period) - person("deduction", period))
            * 0.5,
        ),
    )

    def build(gifts):
        simulation = SimulationBuilder().build_default_simulation(system)
        simulation.set_input("wages", "2020", [100.0])
        simulation.set_input("gifts", "2020", [gifts])
        return simulation

    simulation = build(30.0)
    near(simulation.calculate("owed", "2020"), [35])
    simulation.set_input("gifts", "2020", [0.0])
    near(build(0.0).calculate("owed", "2020"), [45])
    near(simulation.calculate("owed", "2020"), [45])


def test_09_change_from_current_law():
    simulation = _declared_simulation()
    near(
        simulation.calculate("income_tax_change", MONTH_PERIOD),
        np.array(MONTHLY_SALARY) * 0.27,
    )
    simulation.set_input("salary", MONTH_PERIOD, OTHER_MONTHLY_SALARY)
    near(
        simulation.calculate("income_tax_change", MONTH_PERIOD),
        np.array(OTHER_MONTHLY_SALARY) * 0.27,
    )


def test_10_clone_made_after_a_current_law_read():
    simulation = _declared_simulation()
    simulation.calculate("income_tax_change", MONTH_PERIOD)
    simulation.calculate("makes_every_declared_call", MONTH_PERIOD)
    clone = _clone_announced_as_a_branch(simulation)
    clone.set_input("salary", MONTH_PERIOD, OTHER_MONTHLY_SALARY)
    near(
        clone.calculate("income_tax_change", MONTH_PERIOD),
        np.array(OTHER_MONTHLY_SALARY) * 0.27,
    )
    near(
        clone.calculate("makes_every_declared_call", MONTH_PERIOD),
        np.array(OTHER_MONTHLY_SALARY) * 0.15,
    )


# ----- right today? ----- #


def _pot(person, period):
    if period.start.year <= 2010:
        return person("deposit", period)
    return person("pot", period.last_year) + person("deposit", period)


def test_11_long_chain_and_an_unrelated_input():
    system = fixture._one_person_system(
        fixture._yearly_variable("deposit"),
        fixture._yearly_variable("rent_paid"),
        fixture._yearly_variable("pot", _pot),
    )
    simulation = SimulationBuilder().build_default_simulation(system)
    simulation.set_input("deposit", "2010", [1000.0])
    simulation.set_input("rent_paid", "2010", [5.0])
    for year in range(2010, 2026):
        near(simulation.calculate("pot", str(year)), [1000])
    simulation.set_input("rent_paid", "2010", [6.0])
    near(simulation.calculate("pot", "2025"), [1000])


def test_12_long_chain_and_its_own_later_deposit():
    system = fixture._one_person_system(
        fixture._yearly_variable("deposit"), fixture._yearly_variable("pot", _pot)
    )
    simulation = SimulationBuilder().build_default_simulation(system)
    for year in range(2010, 2026):
        simulation.set_input("deposit", str(year), [1000.0 if year == 2010 else 0.0])
    for year in range(2010, 2026):
        simulation.calculate("pot", str(year))
    simulation.set_input("deposit", "2025", [50.0])
    near(simulation.calculate("pot", "2025"), [1050])


def test_13_value_put_in_the_cache_by_hand():
    simulation = two_people()
    simulation.set_input("rent", JANUARY, [500, 600])
    holder = simulation.get_holder("salary")
    march = periods.period("2022-03")
    holder.put_in_cache(np.array([700.0, 800.0]), march)
    near(simulation.calculate("income_tax", march), [105, 120])
    simulation.set_input("rent", JANUARY, [501, 600])
    near(simulation.calculate("income_tax", march), [105, 120])


def test_14_baseline_alias_changed_after_the_branch_input():
    """The branch and the baseline both get the new salary, then compare."""
    from policyengine_core.country_template.entities import Person
    from policyengine_core.variables import Variable

    class alias_tax(Variable):
        label = "Tax under the baseline alias"
        value_type = float
        entity = Person
        definition_period = periods.MONTH

        def formula(person, period, parameters):
            return person.simulation.baseline.calculate("income_tax", period)

    simulation = _declared_simulation()
    simulation.tax_benefit_system.add_variable(alias_tax)
    branch = simulation.get_branch("b")
    near(branch.calculate("alias_tax", MONTH_PERIOD), np.array(MONTHLY_SALARY) * 0.15)
    branch.set_input("salary", MONTH_PERIOD, OTHER_MONTHLY_SALARY)
    simulation.baseline.set_input("salary", MONTH_PERIOD, OTHER_MONTHLY_SALARY)
    near(
        branch.calculate("alias_tax", MONTH_PERIOD),
        np.array(OTHER_MONTHLY_SALARY) * 0.15,
    )


# ----- work done again ----- #


@pytest.mark.parametrize("kind", ["unrelated", "same_value"])
def test_15_how_often_a_formula_runs(kind):
    simulation = fixture.branching_simulation()
    simulation.set_input("rent", "2020-01", [1.0, 2.0, 3.0])
    simulation.calculate("agi", "2020")
    fixture.FORMULA_RUNS["agi"] = 0
    if kind == "unrelated":
        simulation.set_input("rent", "2020-01", [9.0, 2.0, 3.0])
    else:
        simulation.set_input("earn", "2020", np.array([10.0, 20.0, 30.0]))
    simulation.calculate("agi", "2020")
    assert fixture.FORMULA_RUNS["agi"] == 0


# ----- custom handler, and the holder's own method ----- #


@pytest.mark.parametrize("calculated_before", [False, True])
def test_16_handler_that_calculates_before_it_stores(calculated_before):
    def spread(holder, period, array):
        holder.simulation.calculate("levy", "2020-01")
        for month in period.get_subperiods(periods.MONTH):
            holder._set(month, np.asarray(array) / 12)

    system = fixture._one_person_system(
        fixture._monthly("pay", set_input=spread),
        fixture._monthly("levy", lambda person, period: person("pay", period) * 0.5),
        fixture._monthly("other", lambda person, period: np.ones(person.count)),
    )
    simulation = SimulationBuilder().build_default_simulation(system)
    if calculated_before:
        simulation.calculate("other", "2020-01")
    simulation.set_input("pay", "2020", np.array([1200.0]))
    near(simulation.calculate("levy", "2020-01"), [50])


def test_17_holder_method_on_the_original_simulation():
    simulation = two_people()
    simulation.calculate("income_tax", JANUARY)
    simulation.get_holder("salary").set_input(JANUARY, [2000, 1000])
    near(simulation.calculate("income_tax", JANUARY), [300, 150])


def test_18_failed_input_leaves_results():
    simulation = two_people()
    simulation.calculate("income_tax", JANUARY)
    with pytest.raises(ValueError):
        simulation.set_input("salary", JANUARY, [1, 2, 3])
    near(simulation.calculate("income_tax", JANUARY), [450, 150])
    simulation.set_input("salary", JANUARY, [2000, 1000])
    near(simulation.calculate("income_tax", JANUARY), [300, 150])


@pytest.mark.parametrize("calls", [1, 3])
def test_20_formula_that_sets_an_input_on_its_own_simulation(calls):
    runs = []

    def result(person, period):
        runs.append(1)
        amount = person("source", period)
        person.simulation.set_input("source", period, [3.0])
        return amount * 2

    system = fixture._one_person_system(
        fixture._yearly_variable("source"),
        fixture._yearly_variable("result", result),
        fixture._yearly_variable("outer", lambda person, period: person("result", period)),
    )
    simulation = SimulationBuilder().build_default_simulation(system)
    simulation.set_input("source", "2020", [3.0])
    for _ in range(calls):
        near(simulation.calculate("outer", "2020"), [6])
    kept = simulation.get_array("result", periods.period("2020")) is not None
    assert (len(runs), kept) == (1, True)


# ----- the US model ----- #

US_COMMIT = "69d43299b041e9c1d181d1ade0e40290e075335c"
US_CASE = """
import json, sys
sys.path[:0] = [{core!r}, {us!r}]
from policyengine_us import Simulation

def build(gifts, wages=150_000):
    return Simulation(situation={{
        "people": {{"p": {{"age": {{"2026": 45}}, "employment_income": {{"2026": wages}},
                         "charitable_cash_donations": {{"2026": gifts}}}}}},
        "households": {{"h": {{"members": ["p"], "state_code": {{"2026": "TX"}}}}}},
    }})

def read(simulation):
    return [round(float(simulation.calculate(name, 2026)[0]), 2) for name in
            ("income_tax", "tax_unit_itemizes", "taxable_income_deductions", "household_net_income")]

out = {{}}
for first, second in ((60_000, 0), (0, 60_000)):
    simulation = build(first)
    row = {{"first": read(simulation)}}
    simulation.set_input("charitable_cash_donations", 2026, [second])
    row["after"] = read(simulation)
    row["fresh"] = read(build(second))
    out[f"gifts {{first}} then {{second}}"] = row
simulation = build(0)
row = {{"first": read(simulation)}}
simulation.set_input("employment_income", 2026, [50_000])
row["after"] = read(simulation)
row["fresh"] = read(build(0, 50_000))
out["wages 150000 then 50000"] = row
print("RESULT " + json.dumps(out))
"""


CORE = str(pathlib.Path(policyengine_core.__file__).parents[1])


@pytest.fixture(scope="module")
def us_tree(tmp_path_factory):
    us = str(tmp_path_factory.mktemp("trees") / "us")
    subprocess.run(["git", "init", "-q", us], check=True)
    subprocess.run(
        ["git", "-C", us, "fetch", "-q", "--depth", "1"]
        + ["https://github.com/PolicyEngine/policyengine-us", US_COMMIT],
        check=True,
    )
    subprocess.run(["git", "-C", us, "checkout", "-q", "FETCH_HEAD"], check=True)
    return us


def test_19_us_household_changes_its_gifts(us_tree):
    done = subprocess.run(
        [sys.executable, "-I", "-B", "-c", US_CASE.format(core=CORE, us=us_tree)],
        capture_output=True,
        text=True,
    )
    lines = [line for line in done.stdout.splitlines() if line.startswith("RESULT ")]
    assert lines, done.stdout[-1500:] + done.stderr[-3000:]
    result = json.loads(lines[-1][7:])
    wrong = {
        name: row
        for name, row in result.items()
        if not np.allclose(row["after"], row["fresh"], rtol=1e-5)
    }
    assert wrong == {}, json.dumps(result)


US_TEST_FILES = [
    "test_social_security_input_state_machine",
    "test_social_security_inputs",
    "test_social_security_real_core",
    "test_medicaid_ltss_companion_inputs",
    "test_medicaid_ltss_batch6_a_invariants",
    "test_override_branches",
    "test_text_geography_inputs",
    "test_reform_baseline_arm_inputs",
    "test_per_capita_uprating",
    "test_part_d_lis",
    "test_behavioral_response_measurement_copies",
    "test_csfp_takeup_invariants",
    "test_ssi_deeming_calculation_counts",
]


def test_21_us_python_tests(us_tree):
    code = (
        "import sys; sys.path[:0] = [%r, %r]; import pytest; "
        "sys.exit(pytest.main(sys.argv[1:]))" % (CORE, us_tree)
    )
    files = [f"policyengine_us/tests/core/{name}.py" for name in US_TEST_FILES]
    try:
        done = subprocess.run(
            [sys.executable, "-B", "-c", code, "-q", "-p", "no:cacheprovider"]
            + ["--tb=line", "-rfE", *files],
            cwd=us_tree,
            capture_output=True,
            text=True,
            timeout=2700,
        )
        text, code = done.stdout, done.returncode
    except subprocess.TimeoutExpired as error:
        text, code = (error.stdout or b"").decode(errors="replace"), "out of time"
    failed = [line[:300] for line in text.splitlines() if line.startswith(("FAILED", "ERROR"))]
    assert code == 0, "\n".join([str(code), *failed[:60], *text.splitlines()[-4:]])
