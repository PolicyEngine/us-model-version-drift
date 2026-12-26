"""Small cases about rebuilding a simulation and about reforms that store inputs."""

import gc
import json
import os
import pathlib
import shutil
import subprocess
import sys

import numpy as np
import pytest

import policyengine_core
from policyengine_core import periods
from policyengine_core.country_template import CountryTaxBenefitSystem
from policyengine_core.experimental import MemoryConfig
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation, SimulationBuilder
from policyengine_core.tracers import SimpleTracer
from tests.fixtures.reform_holders import build as build_yearly

JANUARY = periods.period("2022-01")
FEBRUARY = periods.period("2022-02")


def near(first, second):
    np.testing.assert_allclose(np.asarray(first), np.asarray(second), rtol=1e-6)


def two_people(inputs=None, system=None, simulation=None):
    """Person a gets ``inputs``; person b enters nothing; the last household is empty."""
    return SimulationBuilder().build_from_entities(
        system or CountryTaxBenefitSystem(),
        {
            "persons": {"a": inputs or {}, "b": {}},
            "households": {
                "h1": {"parents": ["a"], "rent": {"2022-01": 300}},
                "h2": {"parents": ["b"]},
                "h3": {"parents": []},
            },
        },
        **({} if simulation is None else {"simulation": simulation}),
    )


SALARIES = {"salary": {"2022-01": 3000, "2022-02": 1000}, "birth": {"ETERNITY": "1980-01-01"}}


class DoubleTax(Reform):
    def apply(self):
        self.modify_parameters(self.double)

    @staticmethod
    def double(parameters):
        parameters.taxes.income_tax_rate.update(
            start=periods.instant("2015-01-01"), value=0.3
        )
        return parameters


# ----- taking over another simulation's populations ----- #


def test_01_receiver_gives_the_givers_results_and_export():
    giver = two_people(SALARIES)
    receiver = two_people({"salary": {"2022-01": 9}})
    receiver.calculate("income_tax", JANUARY)
    receiver.build_from_populations(giver.populations)
    fresh = two_people(SALARIES)
    for name in ("salary", "income_tax", "age", "total_taxes"):
        for month in (JANUARY, FEBRUARY):
            near(receiver.calculate(name, month), fresh.calculate(name, month))
    assert receiver.to_input_dataframe().astype(str).to_dict("list") == (
        fresh.to_input_dataframe().astype(str).to_dict("list")
    )


def test_02_reform_after_taking_over_keeps_the_inputs():
    giver = two_people(SALARIES)
    receiver = two_people()
    receiver.build_from_populations(giver.populations)
    receiver.apply_reform(DoubleTax)
    near(receiver.calculate("income_tax", JANUARY), [900, 0])
    near(receiver.calculate("income_tax", FEBRUARY), [300, 0])


def test_03_tax_entered_before_a_rebuild_is_forgotten():
    simulation = two_people({"income_tax": {"2022-01": 5}})
    simulation.build_from_populations(
        simulation.tax_benefit_system.instantiate_entities()
    )
    two_people(SALARIES, simulation.tax_benefit_system, simulation)
    near(simulation.calculate("income_tax", JANUARY), [450, 0])
    simulation.apply_reform(DoubleTax)
    near(simulation.calculate("income_tax", JANUARY), [900, 0])


def test_04_first_construction_from_populations_that_hold_inputs():
    giver = two_people(SALARIES)
    receiver = Simulation(giver.tax_benefit_system, populations=giver.populations)
    near(receiver.calculate("income_tax", JANUARY), [450, 0])
    receiver.set_input("salary", FEBRUARY, [2000, 0])
    near(receiver.calculate("income_tax", FEBRUARY), [300, 0])
    receiver.apply_reform(DoubleTax)
    near(receiver.calculate("income_tax", FEBRUARY), [600, 0])


def test_05_first_construction_then_a_reform_keeps_the_givers_inputs():
    giver = two_people(SALARIES)
    receiver = Simulation(giver.tax_benefit_system, populations=giver.populations)
    receiver.apply_reform(DoubleTax)
    near(receiver.calculate("income_tax", JANUARY), [900, 0])


def test_06_giver_goes_on_after_the_handover():
    giver = two_people(SALARIES)
    Simulation(giver.tax_benefit_system, populations=giver.populations)
    march = periods.period("2022-03")
    giver.set_input("salary", march, [2000, 0])
    giver.apply_reform(DoubleTax)
    near(giver.calculate("income_tax", march), [600, 0])


def _on_disk(inputs):
    """A simulation that keeps its values in files."""
    simulation = two_people()
    simulation.memory_config = MemoryConfig(max_memory_occupation=0)
    for population in simulation.populations.values():
        population._holders = {}
    simulation.set_input("salary", JANUARY, inputs)
    simulation.calculate("income_tax", JANUARY)
    return simulation


@pytest.mark.parametrize("how", ["rebuild", "first construction"])
def test_07_values_kept_in_files(how):
    giver = _on_disk([3000, 0])
    if how == "rebuild":
        receiver = two_people()
        receiver.build_from_populations(giver.populations)
    else:
        receiver = Simulation(giver.tax_benefit_system, populations=giver.populations)
    near(receiver.calculate("income_tax", JANUARY), [450, 0])
    receiver.set_input("salary", FEBRUARY, [2000, 0])
    near(receiver.calculate("income_tax", FEBRUARY), [300, 0])


def test_08_values_in_files_outlive_the_giver():
    giver = _on_disk([3000, 0])
    receiver = two_people()
    receiver.memory_config = giver.memory_config
    receiver.build_from_populations(giver.populations)
    del giver
    gc.collect()
    near(receiver.calculate("salary", JANUARY), [3000, 0])


def test_09_branch_input_after_taking_over_results():
    giver = two_people(SALARIES)
    giver.calculate("income_tax", JANUARY)
    receiver = two_people()
    receiver.build_from_populations(giver.populations)
    branch = receiver.get_branch("b")
    branch.set_input("salary", JANUARY, [2000, 0])
    near(branch.calculate("income_tax", JANUARY), [300, 0])


def test_10_rebuild_from_its_own_populations():
    simulation = two_people(SALARIES)
    simulation.calculate("income_tax", JANUARY)
    before = simulation.to_input_dataframe().astype(str).to_dict("list")
    simulation.build_from_populations(simulation.populations)
    assert simulation.to_input_dataframe().astype(str).to_dict("list") == before
    simulation.apply_reform(DoubleTax)
    near(simulation.calculate("income_tax", JANUARY), [900, 0])


# ----- reforms that store inputs ----- #


def supply(simulation, name, values):
    class Supply(Reform):
        def apply(self):
            simulation.set_input(name, "2025", values)

    return Supply


class OwnConstructor(Simulation):
    """Built as policyengine-uk builds its simulation: without core's constructor."""

    def __init__(self, system):
        self.tax_benefit_system = system
        self.branch_name = "default"
        self.invalidated_caches = set()
        self.debug = False
        self.trace = False
        self.tracer = SimpleTracer()
        self.opt_out_cache = False
        self.max_spiral_loops = 10
        self.memory_config = None
        self._data_storage_dir = None
        self.branches = {}
        self.build_from_populations(system.instantiate_entities())


def test_11_reform_that_stores_inputs_while_a_package_builds():
    system = build_yearly().tax_benefit_system
    simulation = OwnConstructor(system)
    SimulationBuilder().build_default_simulation(system, count=2, simulation=simulation)
    simulation.set_input("eligible", "2025", [False, True])
    simulation.apply_reform(supply(simulation, "income", [5, 6]))
    near(simulation.calculate("income", "2025"), [5, 6])
    near(simulation.calculate("award", "2025"), [0, 100])


def test_12_reform_input_is_listed_and_exported():
    simulation = build_yearly()
    simulation.apply_reform(supply(simulation, "income", [5, 6]))
    assert "income" in simulation.input_variables
    simulation.drop_computed_arrays()
    near(simulation.calculate("income", "2025"), [5, 6])


def test_13_reform_that_stores_on_a_clone_or_branch_of_its_simulation():
    simulation = build_yearly()
    others = []

    class OnOthers(Reform):
        def apply(self):
            for other in (simulation.clone(), simulation.get_branch("b")):
                other.apply_reform(supply(other, "income", [5, 6]))
                others.append(other)
            simulation.set_input("annual_value", "2025", [1, 2])

    simulation.apply_reform(OnOthers)
    assert simulation.input_variables == ["eligible", "annual_value"]
    for other in others:
        assert other.input_variables == ["eligible", "income"]
        near(other.calculate("income", "2025"), [5, 6])
    near(simulation.calculate("income", "2025"), [0, 0])


def test_14_reform_that_moves_an_input():
    simulation = build_yearly()
    simulation.set_input("income", "2025", [5, 6])

    class Move(Reform):
        def apply(self):
            simulation.set_input(
                "annual_value", "2025", simulation.calculate("income", "2025")
            )
            simulation.delete_arrays("income")

    simulation.apply_reform(Move)
    near(simulation.calculate("annual_value", "2025"), [5, 6])
    near(simulation.calculate("income", "2025"), [0, 0])


def _household_income():
    from policyengine_core.variables import Variable
    from tests.fixtures.reform_holders import Household

    return type(
        "income",
        (Variable,),
        {
            "value_type": float,
            "entity": Household,
            "definition_period": periods.YEAR,
            "label": "Income of the household",
        },
    )


@pytest.mark.parametrize("change", ["removes", "moves to households"])
def test_15_reform_stores_an_input_and_then_redefines_the_variable(change):
    simulation = build_yearly()

    class StoreAndRedefine(Reform):
        def apply(self):
            simulation.set_input("income", "2025", [5, 6])
            simulation.set_input("annual_value", "2025", [5, 6])
            if change == "removes":
                del self.variables["income"]
            else:
                self.replace_variable(_household_income())

    simulation.apply_reform(StoreAndRedefine)
    near(simulation.calculate("annual_value", "2025"), [5, 6])
    if change != "removes":
        near(simulation.calculate("income", "2025"), [0])


# ----- country models, and the same cases on the main branch ----- #

UK_COMMIT = "a3d8efb2a3766ff2d949c60d3200278cb493e2eb"
US_COMMIT = "69d43299b041e9c1d181d1ade0e40290e075335c"
MAIN_COMMIT = "f54a946a65ba7cb1097c8528ab1cf9f220841688"
INNER = pytest.mark.skipif("INNER_RUN" in os.environ, reason="only the first run")
CORE = str(pathlib.Path(policyengine_core.__file__).parents[1])
UK_CASE = """
import json, sys, traceback
sys.path[:0] = [{core!r}, {uk!r}]
import numpy as np
import pandas as pd
from policyengine_uk import Microsimulation, Simulation
from policyengine_uk.data import UKSingleYearDataset
from policyengine_uk.utils.scenario import Scenario

def dataset():
    return UKSingleYearDataset(
        person=pd.DataFrame({{
            "person_id": [1, 2, 3], "person_benunit_id": [1, 1, 2], "person_household_id": [1, 1, 2],
            "age": [40, 18, 40], "is_claimant_or_partner": [True, False, True],
            "employment_income": [20_000.0, 0.0, 35_000.0],
            "esa_income_reported": [0.0, 3_000.0, 3_000.0],
        }}),
        benunit=pd.DataFrame({{"benunit_id": [1, 2]}}),
        household=pd.DataFrame({{
            "household_id": [1, 2], "household_weight": [1.0, 1.0],
            "dfe_education_spending": [1e9, 1e9], "region": ["LONDON", "WALES"],
        }}),
        fiscal_year=2025,
    )

REFORMS = {{
    "no reform": None,
    "personal allowance 15000": {{"gov.hmrc.income_tax.allowances.personal_allowance.amount": 15_000}},
    "reported benefits": {{"gov.contrib.policyengine.disable_simulated_benefits": True}},
    "education spending 150": {{"gov.dfe.education_spending": 150}},
}}
for name, reform in REFORMS.items():
    for kind in (Simulation, Microsimulation):
        row = {{"case": name, "kind": kind.__name__}}
        try:
            simulation = kind(dataset=dataset(), scenario=None if reform is None else Scenario(parameter_changes=reform, applied_before_data_load=True))
            for variable in ("esa_income", "dfe_education_spending", "household_net_income"):
                row[variable] = [round(float(x), 2) for x in np.asarray(simulation.calculate(variable, 2025))]
        except Exception as error:
            row["error"] = f"{{type(error).__name__}}: {{error}}"[:200]
            row["at"] = [f"{{f.filename.split('/')[-1]}}:{{f.lineno}}" for f in traceback.extract_tb(error.__traceback__)][-3:]
        print("RESULT " + json.dumps(row), flush=True)
"""


def _tree(folder, repository, commit):
    tree = str(folder / repository)
    subprocess.run(["git", "init", "-q", tree], check=True)
    subprocess.run(
        ["git", "-C", tree, "fetch", "-q", "--depth", "1"]
        + [f"https://github.com/PolicyEngine/{repository}", commit],
        check=True,
    )
    subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
    return tree


@pytest.fixture(scope="module")
def main_tree(tmp_path_factory):
    return _tree(tmp_path_factory.mktemp("main"), "policyengine-core", MAIN_COMMIT)


@pytest.fixture(scope="module")
def uk_tree(tmp_path_factory):
    return _tree(tmp_path_factory.mktemp("uk"), "policyengine-uk", UK_COMMIT)


@pytest.fixture(scope="module")
def us_tree(tmp_path_factory):
    return _tree(tmp_path_factory.mktemp("us"), "policyengine-us", US_COMMIT)


def _run(command, limit, **options):
    try:
        done = subprocess.run(
            command, capture_output=True, text=True, timeout=limit, **options
        )
    except subprocess.TimeoutExpired as error:
        parts = [part or b"" for part in (error.stdout, error.stderr)]
        text = "".join(
            part if isinstance(part, str) else part.decode(errors="replace")
            for part in parts
        )
        return "out of time", text
    return done.returncode, done.stdout + done.stderr


@INNER
def test_90_the_same_cases_on_the_main_branch(main_tree, capsys):
    """Prints the main branch's results; it never fails."""
    env = {**os.environ, "PYTHONPATH": main_tree, "INNER_RUN": "1"}
    for name in ["test_probe_core", "test_rebuilt_inputs", "test_reform_input_variables"]:
        shutil.copy(f"{CORE}/tests/core/{name}.py", f"{main_tree}/tests/core/")
        code, text = _run(
            [sys.executable, "-m", "pytest", "-q", "-rA", "--tb=line"]
            + [f"tests/core/{name}.py"],
            240,
            cwd=main_tree,
            env=env,
        )
        kept = [
            line[:230]
            for line in text.splitlines()
            if line.startswith(("PASSED", "FAILED", "ERROR", "E  ", "/")) or " in " in line[-20:]
        ]
        with capsys.disabled():
            print(f"\nMAIN BRANCH {name}: code {code}", *kept, sep="\n", flush=True)


@INNER
@pytest.mark.parametrize("which", ["change", "main"])
def test_91_uk_model(which, uk_tree, main_tree, capsys):
    core = CORE if which == "change" else main_tree
    code, text = _run(
        [sys.executable, "-I", "-B", "-c", UK_CASE.format(core=core, uk=uk_tree)], 420
    )
    rows = [line for line in text.splitlines() if line.startswith("RESULT ")]
    with capsys.disabled():
        print(f"\nUK MODEL, core of the {which}: code {code}", *rows, sep="\n", flush=True)
        if code:
            print(text[-1500:], flush=True)
    assert rows
    assert [row for row in map(json.loads, (line[7:] for line in rows)) if "error" in row] == []


US_TEST_FILES = ["test_social_security_inputs", "test_reform_baseline_arm_inputs"]


@INNER
def test_92_us_python_tests(us_tree, main_tree, capsys):
    """Runs them with the change; repeats what fails with the main branch's core."""

    def run(core, targets, limit):
        start = (
            "import sys; sys.path[:0] = [%r, %r]; import pytest; "
            "sys.exit(pytest.main(sys.argv[1:]))" % (core, us_tree)
        )
        code, text = _run(
            [sys.executable, "-B", "-u", "-c", start, "-v", "-p", "no:cacheprovider"]
            + ["--tb=line", *targets],
            limit,
            cwd=us_tree,
        )
        failed = [
            line.split(" ")[0]
            for line in text.splitlines()
            if "::" in line and (" FAILED" in line or " ERROR" in line)
        ]
        passed = sum(" PASSED" in line for line in text.splitlines())
        return code, passed, list(dict.fromkeys(failed)), text

    files = [f"policyengine_us/tests/core/{name}.py" for name in US_TEST_FILES]
    code, passed, failed, text = run(CORE, files, 330)
    with capsys.disabled():
        print(f"\nUS PYTHON TESTS with the change: code {code}, {passed} passed", flush=True)
        print(*failed[:40], text[-300:], sep="\n", flush=True)
        if failed:
            again = run(main_tree, failed[:40], 200)
            print("the same with the main branch: failed", *again[2], sep="\n", flush=True)
            assert set(failed[:40]) <= set(again[2])
