"""The change merged into master, as it is and with small edits."""

import os
import pathlib
import shutil
import subprocess
import sys

import pytest

HEAD = "11f236b5abe33c083db5b4307b903ab2ca14d344"
BASE = "51c6f47a78431ebcb84641c0d266b426f6aba650"
FILES = [
    "test_public_modules.py", "test_public_names.py", "test_public_members_have_docstrings.py",
    "test_split_modules_keep_their_names.py", "test_spiral_limit_warning.py", "test_cycles.py",
    "test_tracers.py", "test_clone_invalidated_caches.py", "test_dependency_recorder.py",
    "test_dependency_recorder_reads.py", "test_dependency_record_results.py", "test_limit_cases.py",
]
CASES = '"""Cases for the warning when a chain of earlier periods stops short of an input."""\n\nimport warnings\n\nimport numpy as np\nimport pytest\n\nfrom policyengine_core import periods\nfrom policyengine_core.country_template import CountryTaxBenefitSystem, entities\nfrom policyengine_core.simulations import Simulation, SimulationBuilder\nfrom policyengine_core.variables import Variable\nfrom tests.core.test_cycles import Deposit, variable5, variable6\n\n\nclass twice_deposit(Variable):\n    value_type = int\n    entity = entities.Person\n    definition_period = periods.YEAR\n    label = "Twice the deposit"\n\n    def formula(person, period):\n        return 2 * person("Deposit", period)\n\n\nclass savings(Variable):\n    value_type = float\n    entity = entities.Person\n    definition_period = periods.MONTH\n    label = "Monthly savings"\n\n    def formula(person, period):\n        return person("savings", period.last_month) + 1\n\n\nclass household_deposit(Variable):\n    value_type = int\n    entity = entities.Household\n    definition_period = periods.YEAR\n    label = "Deposits in a household"\n\n    def formula(household, period):\n        return household.sum(household.members("Deposit", period))\n\n\ndef system():\n    built = CountryTaxBenefitSystem()\n    built.add_variables(Deposit, twice_deposit, savings, household_deposit, variable5, variable6)\n    return built\n\n\ndef two_people(tax_benefit_system):\n    """One person in the first household, none in the second, one in the third."""\n    builder = SimulationBuilder()\n    builder.create_entities(tax_benefit_system)\n    builder.declare_person_entity("person", ["a", "b"])\n    home = builder.declare_entity("household", ["first", "empty", "third"])\n    builder.join_with_persons(home, np.array(["first", "third"]), np.array(["first_parent", "first_parent"]))\n    return builder.build(tax_benefit_system)\n\n\ndef ask(simulation, name, period):\n    """The value, and the texts of the limit warnings."""\n    with warnings.catch_warnings(record=True) as caught:\n        warnings.simplefilter("always")\n        value = simulation.calculate(name, period)\n    return value.tolist(), [str(w.message) for w in caught if type(w.message).__name__ == "SpiralLimitWarning"]\n\n\n# 1. Two people, one with an input (0 for the other); a household with nobody in it.\ndef test_two_people_and_an_empty_household():\n    simulation = two_people(system())\n    simulation.set_input("Deposit", "2020", np.array([500, 0]))\n    value, texts = ask(simulation, "household_deposit", "2035")\n    assert value == [10, 0, 10]\n    assert len(texts) == 1\n    assert "2020" in texts[0]\n    assert "2025" in texts[0]\n    simulation = two_people(system())\n    simulation.max_spiral_loops = 20\n    simulation.set_input("Deposit", "2020", np.array([500, 0]))\n    assert ask(simulation, "household_deposit", "2035") == ([515, 0, 15], [])\n\n\n# 2. A monthly variable with a value for one month.\ndef test_monthly_variable():\n    simulation = two_people(system())\n    simulation.set_input("savings", "2020-01", np.array([100.0, 0.0]))\n    # Ten steps back from 2020-11 reach January: the input is found.\n    assert ask(simulation, "savings", "2020-11") == ([110, 10], [])\n    simulation = two_people(system())\n    simulation.set_input("savings", "2020-01", np.array([100.0, 0.0]))\n    value, texts = ask(simulation, "savings", "2020-12")\n    assert value == [10, 10]\n    assert len(texts) == 1\n    assert "2020-02" in texts[0]\n    assert "2020-01" in texts[0]\n\n\n# 3. The exact edge for a yearly variable: ten steps reach the input, eleven don\'t.\n@pytest.mark.parametrize(("year", "expected", "count"), [("2034", 510, 0), ("2035", 10, 1)])\ndef test_the_edge(year, expected, count):\n    simulation = two_people(system())\n    simulation.set_input("Deposit", "2024", np.array([500, 500]))\n    value, texts = ask(simulation, "Deposit", year)\n    assert value == [expected, expected]\n    assert len(texts) == count\n\n\n# 4. A branch reads its parent\'s input and its own.\ndef test_branch_reads_the_parents_input():\n    simulation = two_people(system())\n    simulation.set_input("Deposit", "2010", np.array([500, 0]))\n    branch = simulation.get_branch("other")\n    value, texts = ask(branch, "Deposit", "2035")\n    assert value == [10, 10]\n    assert len(texts) == 1\n    assert "2010" in texts[0]\n    # A sibling warns too, and the first branch stays quiet the second time.\n    assert len(ask(simulation.get_branch("second"), "Deposit", "2035")[1]) == 1\n    assert ask(branch, "Deposit", "2040")[1] == []\n\n\n# 5. An input that only a branch holds: the parent has no input and says nothing.\ndef test_input_in_a_branch_only():\n    simulation = two_people(system())\n    simulation.get_branch("other").set_input("Deposit", "2010", np.array([500, 0]))\n    assert ask(simulation, "Deposit", "2035") == ([10, 10], [])\n\n\n# 6. A value calculated before is not an input.\ndef test_calculated_value_is_not_an_input():\n    simulation = two_people(system())\n    simulation.calculate("Deposit", "2012")\n    assert ask(simulation, "Deposit", "2035")[1] == []\n\n\n# 7. The limit raised, but not enough.\ndef test_limit_raised_too_little_warns_again():\n    simulation = two_people(system())\n    simulation.set_input("Deposit", "2010", np.array([50000, 50000]))\n    assert len(ask(simulation, "Deposit", "2035")[1]) == 1\n    simulation.max_spiral_loops = 20\n    value, texts = ask(simulation, "Deposit", "2035")\n    assert value == [20, 20]\n    assert len(texts) == 1\n\n\n# 8. The limit raised after a calculation: what read the variable keeps the wrong value.\ndef test_reader_after_the_limit_is_raised():\n    simulation = two_people(system())\n    simulation.set_input("Deposit", "2024", np.array([50000, 50000]))\n    value, texts = ask(simulation, "twice_deposit", "2035")\n    assert value == [20, 20]\n    assert len(texts) == 1\n    simulation.max_spiral_loops = 20\n    assert ask(simulation, "twice_deposit", "2035")[0] == [100022, 100022]\n\n\n# 9. Warnings turned into errors: the same request fails both times.\ndef test_warning_as_an_error_fails_both_times():\n    simulation = two_people(system())\n    simulation.set_input("Deposit", "2020", np.array([500, 0]))\n    failures = 0\n    for _ in range(2):\n        with warnings.catch_warnings():\n            warnings.simplefilter("error")\n            try:\n                simulation.calculate("Deposit", "2035")\n            except UserWarning:\n                failures += 1\n    assert failures == 2\n\n\n# 10. A reform of the variable, and an eternal input beside it.\ndef test_reform_and_eternal_input():\n    from policyengine_core.reforms import Reform\n\n    class Doubles(Variable):\n        value_type = int\n        entity = entities.Person\n        definition_period = periods.YEAR\n        label = "Deposit"\n\n        def formula(person, period):\n            return 2 * person("Deposit", period.last_year) + 1\n\n    Doubles.__name__ = "Deposit"\n\n    class Change(Reform):\n        def apply(self):\n            self.update_variable(Doubles)\n\n    simulation = two_people(Change(system()))\n    simulation.set_input("birth", periods.ETERNITY, np.array(["1980-01-01", "1990-01-01"], dtype="datetime64[D]"))\n    simulation.set_input("Deposit", "2020", np.array([1, 0]))\n    value, texts = ask(simulation, "Deposit", "2023")\n    # 1 -> 3 -> 7 -> 15, and 0 -> 1 -> 3 -> 7.\n    assert (value, texts) == ([15, 7], [])\n    value, texts = ask(two_people_with(Change(system()), "2010"), "Deposit", "2023")\n    # From nothing in 2013, ten doublings plus one: 2**10 - 1.\n    assert value == [1023, 1023]\n    assert len(texts) == 1\n\n\ndef two_people_with(tax_benefit_system, year):\n    simulation = two_people(tax_benefit_system)\n    simulation.set_input("Deposit", year, np.array([1, 0]))\n    return simulation\n\n\n# 11. Recorded dependencies: the check reads the list of inputs inside the calculation.\ndef test_recording_gives_the_same_values():\n    simulation = two_people(system())\n    simulation.set_input("Deposit", "2020", np.array([500, 0]))\n    with simulation.record_dependencies() as record:\n        value, _ = ask(simulation, "Deposit", "2035")\n    assert value == [10, 10]\n    assert record is not None\n\n\n# 12. Two variables that read each other, with an input on one only.\ndef test_two_variables_that_read_each_other():\n    simulation = two_people(system())\n    simulation.max_spiral_loops = 1\n    simulation.set_input("variable6", "2024-01", np.array([100, 100]))\n    value, texts = ask(simulation, "variable5", "2025-02")\n    print("variable5 2025-02", value, texts)\n    assert len(texts) == 1\n\n\ndef test_a_simulation_object_is_still_released():\n    import gc\n    import weakref\n\n    simulation = two_people(system())\n    simulation.set_input("Deposit", "2020", np.array([500, 0]))\n    ask(simulation, "Deposit", "2035")\n    alive = weakref.ref(simulation)\n    del simulation\n    gc.collect()\n    assert alive() is None\n'
RECORD = """
import sys, warnings
sys.path[:0] = [sys.argv[1]]
warnings.simplefilter("always")
from policyengine_core.country_template import CountryTaxBenefitSystem
from policyengine_core.simulations import SimulationBuilder
from tests.core.test_cycles import Deposit
import json
system = CountryTaxBenefitSystem()
system.add_variables(Deposit)
simulation = SimulationBuilder().build_default_simulation(system)
simulation.set_input("Deposit", "2020", [500])
for turn in ("first", "second"):
    with simulation.record_dependencies() as record:
        value = simulation.calculate("Deposit", "2035").tolist()
    text = json.dumps(record.to_json())
    print("RECORD", turn, value, "lists of periods read:", text.count('"known_periods_reads"'), "order only:", text.count('"order_only_known_periods"'))
"""


def git(tree, *command, **more):
    return subprocess.run(["git", "-C", str(tree), *command], check=True, capture_output=True, **more).stdout


@pytest.fixture(scope="module")
def merged(tmp_path_factory):
    source = pathlib.Path(__file__).resolve().parents[2]
    target = tmp_path_factory.mktemp("merged") / "core"
    shutil.copytree(source, target)
    for commit in (HEAD, BASE):
        git(target, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-core", commit)
    patch = git(target, "diff", "--binary", BASE, HEAD)
    git(target, "apply", input=patch)
    (target / "tests" / "core" / "test_probe_core.py").unlink()
    (target / "tests" / "core" / "test_limit_cases.py").write_text(CASES)
    return target


def swap(file, *pairs):
    text = file.read_text()
    for old, new in pairs:
        assert text.count(old) == 1, (file.name, old, text.count(old))
        text = text.replace(old, new)
    file.write_text(text)


@pytest.fixture(scope="module")
def edited(merged, tmp_path_factory):
    target = tmp_path_factory.mktemp("edited") / "core"
    shutil.copytree(merged, target)
    core = target / "policyengine_core"
    (core / "warnings" / "spiral_limit_warning.py").write_text(
        '"""The ``SpiralLimitWarning`` warning, for a calculation that stops short of an input."""\n\n\n'
        "class SpiralLimitWarning(UserWarning):\n"
        '    """A calculation used the default before reaching an earlier input."""\n'
    )
    swap(core / "warnings" / "__init__.py", ("from .tempfile_warning import", "from .spiral_limit_warning import SpiralLimitWarning as SpiralLimitWarning\nfrom .tempfile_warning import"))
    swap(core / "errors" / "__init__.py", ("from .spiral_error import SpiralLimitWarning as SpiralLimitWarning\n", ""))
    swap(core / "errors" / "spiral_error.py", ('\n\nclass SpiralLimitWarning(UserWarning):\n    """A calculation used the default before reaching an earlier input."""\n', ""))
    swap(
        core / "simulations" / "_simulation_cached_calculation.py",
        ("from policyengine_core.errors import SpiralError, SpiralLimitWarning\n", "from policyengine_core.errors import SpiralError\n"),
        ("from policyengine_core.variables import QuantityType, Variable\n", "from policyengine_core.variables import QuantityType, Variable\nfrom policyengine_core.warnings import SpiralLimitWarning\n"),
        ("WeakKeyDictionary[_CachedCalculation, set[tuple[str, str]]]", "WeakKeyDictionary[_CachedCalculation, set[tuple[str, str, int]]]"),
        ("key = (self.branch_name, name)", "key = (self.branch_name, name, self.max_spiral_loops)"),
        ("        inputs = holder.get_input_periods(self.branch_name)\n        latest", "        with order_only_check():\n            inputs = holder.get_input_periods(self.branch_name)\n        latest"),
        ("        warned.add(key)\n        warnings.warn(", "        warnings.warn("),
        ("            SpiralLimitWarning,\n            stacklevel=3,\n        )\n", "            SpiralLimitWarning,\n            stacklevel=3,\n        )\n        warned.add(key)\n"),
    )
    swap(target / "tests" / "core" / "test_spiral_limit_warning.py", ("from policyengine_core.errors import SpiralLimitWarning\nfrom policyengine_core.simulations import Simulation, SimulationBuilder\n", "from policyengine_core.simulations import Simulation, SimulationBuilder\nfrom policyengine_core.warnings import SpiralLimitWarning\n"))
    swap(target / "tests" / "fixtures" / "split_class_members.json", ('    "_uncached_fallback": "function",\n    "apply_reform": "function",\n', '    "_uncached_fallback": "function",\n    "_warn_spiral_limit": "function",\n    "apply_reform": "function",\n'))
    return target


def run(tree, label, capsys):
    env = {**os.environ, "PYTHONPATH": str(tree)}
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--disable-warnings", "--tb=line", *(f"tests/core/{name}" for name in FILES if (tree / "tests" / "core" / name).exists())],
        cwd=tree, env=env, capture_output=True, text=True, timeout=900, check=False,
    )
    lines = [line[:300] for line in done.stdout.splitlines() if line.startswith(("FAILED", "ERROR")) or " passed" in line or " failed" in line]
    recorded = subprocess.run([sys.executable, "-c", RECORD, str(tree)], cwd=tree, env=env, capture_output=True, text=True, timeout=300, check=False)
    with capsys.disabled():
        print(f"\n{label}\n" + "\n".join(lines) + "\n" + recorded.stdout[-1500:] + recorded.stderr[-1200:])


def test_merged_into_master(merged, capsys):
    run(merged, "MERGED INTO MASTER", capsys)


def test_merged_with_the_edits(edited, capsys):
    run(edited, "MERGED, WITH THE EDITS", capsys)
