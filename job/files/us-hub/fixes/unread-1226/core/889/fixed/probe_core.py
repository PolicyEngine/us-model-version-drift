"""Cases for a reform that edits its parameters more than once."""

import copy
import json
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from policyengine_core.country_template import CountryTaxBenefitSystem
from policyengine_core.reforms import Reform
from policyengine_core.simulations import SimulationBuilder

DAY = "2017-01-01"
MONTH = "2017-01"


def income(tree):
    tree.benefits.basic_income.update(period="2017", value=800)
    return tree


def rate(tree):
    tree.taxes.income_tax_rate.update(period="2017", value=0.3)
    return tree


def read(system):
    values = system.parameters(DAY)
    return [float(values.benefits.basic_income), float(values.taxes.income_tax_rate)]


class DirectThenModifier(Reform):
    def apply(self):
        income(self.parameters)
        self.modify_parameters(rate)


class ModifierIncome(Reform):
    def apply(self):
        self.modify_parameters(income)


class ModifierRate(Reform):
    def apply(self):
        self.modify_parameters(rate)


class BothModifiers(Reform):
    def apply(self):
        self.modify_parameters(income)
        self.modify_parameters(rate)


class PropertyTree:
    """Holds the tree under another name behind a property, as a country can."""

    @property
    def parameters(self):
        return self.__dict__["held_tree"]

    @parameters.setter
    def parameters(self, value):
        self.__dict__["held_tree"] = value


def hold(system):
    base = type(system)
    system.__class__ = type(base.__name__, (PropertyTree, base), {})
    system.__dict__["held_tree"] = system.__dict__.pop("parameters", None)
    return system


def two_households(system):
    """One person of 40 with 3,000 a month, one of 30 with none, an empty household."""
    builder = SimulationBuilder()
    builder.create_entities(system)
    builder.declare_person_entity("person", ["a", "b"])
    home = builder.declare_entity("household", ["first", "empty", "second"])
    builder.join_with_persons(home, np.array(["first", "second"]), np.array(["first_parent", "first_parent"]))
    simulation = builder.build(system)
    simulation.set_input("age", MONTH, np.array([40, 30]))
    simulation.set_input("salary", MONTH, np.array([3000.0, 0.0]))
    return simulation


# 1. Two people, one with a salary, one month; an empty household between them.
def test_two_people_and_an_empty_household():
    simulation = two_households(DirectThenModifier(CountryTaxBenefitSystem()))
    # 3,000 x 30% for the first, nothing for the second.
    assert simulation.calculate("income_tax", MONTH).tolist() == pytest.approx([900, 0])
    # 800 for each adult; nobody lives in the household in the middle.
    assert simulation.calculate("total_benefits", MONTH).tolist() == pytest.approx([800, 0, 800])


# 2. The value entered for one month stays in that month, and other years keep current law.
def test_one_month_and_another_year():
    simulation = two_households(BothModifiers(CountryTaxBenefitSystem()))
    assert simulation.calculate("income_tax", "2017-02").tolist() == [0, 0]
    simulation.set_input("salary", "2018-01", np.array([3000.0, 0.0]))
    simulation.set_input("age", "2018-01", np.array([41, 31]))
    assert simulation.calculate("income_tax", "2018-01").tolist() == pytest.approx([450, 0])
    assert simulation.calculate("basic_income", "2018-01").tolist() == [600, 600]


# 3. A yearly variable (housing tax) is untouched by either edit.
def test_yearly_variable():
    current, reformed = (two_households(s) for s in (CountryTaxBenefitSystem(), BothModifiers(CountryTaxBenefitSystem())))
    for simulation in (current, reformed):
        simulation.set_input("accommodation_size", MONTH, np.array([100.0, 0.0, 50.0]))
    assert reformed.calculate("housing_tax", "2017").tolist() == current.calculate("housing_tax", "2017").tolist()


# 4. A branch of a reformed simulation reads the same parameters.
def test_branch():
    simulation = two_households(BothModifiers(CountryTaxBenefitSystem()))
    branch = simulation.get_branch("other", clone_system=True)
    branch.set_input("salary", MONTH, np.array([1000.0, 2000.0]))
    assert branch.calculate("income_tax", MONTH).tolist() == pytest.approx([300, 600])
    assert simulation.calculate("income_tax", MONTH).tolist() == pytest.approx([900, 0])


# 5. A second reform applied to a simulation whose system is a reform.
def test_reform_applied_to_a_simulation_on_a_reform():
    simulation = two_households(ModifierIncome(CountryTaxBenefitSystem()))
    simulation.apply_reform(ModifierRate)
    assert read(simulation.tax_benefit_system) == pytest.approx([800, 0.3])
    assert simulation.calculate("basic_income", MONTH).tolist() == [800, 800]


# 6. The same when the system holds its tree behind a property.
def test_second_reform_on_a_system_with_a_property():
    system = hold(ModifierIncome(CountryTaxBenefitSystem()))
    ModifierRate.apply(system)
    assert read(system) == pytest.approx([800, 0.3])


def test_one_reform_with_both_calls_on_a_system_with_a_property():
    class Nothing(Reform):
        def apply(self):
            pass

    system = hold(Nothing(CountryTaxBenefitSystem()))
    BothModifiers.apply(system)
    assert read(system) == pytest.approx([800, 0.3])


def test_direct_edit_then_modifier_on_a_system_with_a_property():
    system = hold(ModifierIncome(CountryTaxBenefitSystem()))
    DirectThenModifier.apply(system)
    assert read(system) == pytest.approx([800, 0.3])


# 7. A reform that only changes a variable keeps the parameters it was built on.
def test_variable_only_reform_is_a_snapshot():
    class Variables(Reform):
        def apply(self):
            self.neutralize_variable("pension")

    baseline = CountryTaxBenefitSystem()
    reform = Variables(baseline)
    income(baseline.parameters)
    assert read(reform) == [600, 0.15]
    income(reform.parameters)
    rate(reform.parameters)
    assert read(baseline) == [800, 0.15]


# 8. Read, edit, read again, on a system whose top node is a shallow copy.
def test_edit_after_a_read_when_the_top_node_is_a_shallow_copy():
    class ReadEditRead(Reform):
        def apply(self):
            self.seen = [float(self.parameters(DAY).benefits.basic_income)]
            income(self.parameters)
            self.seen.append(float(self.parameters(DAY).benefits.basic_income))

    baseline = CountryTaxBenefitSystem()
    root = copy.copy(baseline.parameters)
    root._at_instant_cache = {}
    baseline.parameters = root
    reform = ReadEditRead(baseline)
    assert reform.seen == [600, 800]
    assert read(baseline)[0] == 600


# 9. ``apply`` that hands a copy of itself to something that moves the tree.
def test_apply_that_hands_over_a_copy_of_itself():
    class HandsOver(Reform):
        def apply(self):
            self.handed = hold(copy.copy(self))
            self.seen = read(self.handed) if self.handed.parameters is not None else None

    assert HandsOver(CountryTaxBenefitSystem()).seen == [600, 0.15]


# 10. The order of reforms, given as a tuple, and by hand.
def test_order_of_two_reforms():
    system = CountryTaxBenefitSystem()
    assert read(ModifierRate(ModifierIncome(system))) == pytest.approx([800, 0.3])
    assert read(ModifierIncome(ModifierRate(system))) == pytest.approx([800, 0.3])
    assert read(system) == [600, 0.15]


# 12. The time a variables-only reform takes to copy the parameters.
def test_the_copy_of_a_variable_only_reform_is_in_the_step_times(monkeypatch):
    import time

    import policyengine_core.reforms.reform as module
    from policyengine_core import record_step_timings

    class Variables(Reform):
        def apply(self):
            self.neutralize_variable("pension")

    real = module.deepcopy_without_reads

    def slow(tree):
        time.sleep(0.5)
        return real(tree)

    monkeypatch.setattr(module, "deepcopy_without_reads", slow)
    system = CountryTaxBenefitSystem()
    with record_step_timings() as timings:
        Variables(system)
    step = next(step for step in timings.steps if step.name == "Reform.__init__")
    names = [step.name for step in timings.steps]
    assert (step.wall_seconds >= 0.5, timings.counting_wall_seconds < 0.5) == (True, True), (step.wall_seconds, timings.wall_seconds, timings.counting_wall_seconds, names)


# 13. The same commit with three edits: the clone in ``__init__`` as before, no
# ``__getattr__`` branch, and ``current = self.parameters``.
@pytest.fixture(scope="module")
def edited_core(tmp_path_factory):
    import shutil

    source = pathlib.Path(__file__).resolve().parents[2]
    target = tmp_path_factory.mktemp("edited") / "core"
    shutil.copytree(source, target, ignore=shutil.ignore_patterns(".git"))
    file = target / "policyengine_core" / "reforms" / "reform.py"
    text = file.read_text()
    for old, new in EDITS:
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    file.write_text(text)
    return target


EDITS = [
    (
        "        # Defer the private tree until the first direct access or modifier.\n"
        "        # A first modifier can then make the only copy it needs.\n"
        "        del self.parameters\n",
        "        if baseline.parameters is not None:\n"
        "            self.parameters = baseline.parameters.clone()\n",
    ),
    (
        "        # Even a variable-only reform must have a snapshot when it returns.\n"
        "        if \"parameters\" not in vars(self):\n"
        "            self.parameters = deepcopy_without_reads(baseline.parameters)\n",
        "",
    ),
    (
        "        if attribute == \"parameters\":\n"
        "            self.parameters = deepcopy_without_reads(self.baseline.parameters)\n"
        "            return self.parameters\n",
        "",
    ),
    (
        "        current = (\n"
        "            self.parameters if \"parameters\" in vars(self) else self.baseline.parameters\n"
        "        )\n",
        "        current = self.parameters\n",
    ),
]


def test_core_tests_with_the_edits(edited_core, capsys):
    import os

    probe = edited_core / "tests" / "core" / "test_probe_core.py"
    text = probe.read_text()
    probe.write_text(text[: text.index("# 12. The time")])
    files = ["test_probe_core.py", "test_reform_keeps_earlier_changes.py", "test_reform_parameter_isolation.py", "test_reforms.py", "test_step_timings.py"]
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *(f"tests/core/{name}" for name in files)],
        cwd=edited_core, env={**os.environ, "PYTHONPATH": str(edited_core)}, capture_output=True, text=True, timeout=900, check=False,
    )
    with capsys.disabled():
        print("\nWITH THE EDITS\n" + done.stdout[-3500:])


@pytest.fixture(scope="module")
def us(edited_core, tmp_path_factory):
    folder = tmp_path_factory.mktemp("us")
    tree = str(folder / "tree")
    subprocess.run(["git", "init", "-q", tree], check=True)
    subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", US], check=True)
    subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
    script = folder / "held.py"
    script.write_text(SCRIPT)
    done = subprocess.run([sys.executable, "-I", "-B", str(script), str(edited_core), tree], capture_output=True, text=True, timeout=2400, check=False)
    text = done.stdout[-6000:] + done.stderr[-3000:]
    results = {}
    for line in done.stdout.splitlines():
        if line.startswith("RESULT "):
            results = json.loads(line[7:])
    return results, text


# 14. The US model at one commit, with the edited core.
US = "69d43299b041e9c1d181d1ade0e40290e075335c"
SCRIPT = """
import gc, json, sys, time
sys.path[:0] = [sys.argv[1], sys.argv[2]]
from policyengine_us.system import system
from policyengine_us import Simulation
import policyengine_core
from policyengine_core.parameters.parameter_node import deepcopy_without_reads
from policyengine_core.periods import instant
from policyengine_core.reforms import Reform

out = {"core": policyengine_core.__file__}

def credit(tree):
    tree.gov.irs.credits.ctc.amount.base.brackets[0].amount.update(start=instant("2026-01-01"), value=5000)
    return tree

def deduction(tree):
    tree.gov.irs.deductions.standard.amount.SINGLE.update(start=instant("2026-01-01"), value=40000)
    return tree

class A(Reform):
    def apply(self): self.modify_parameters(credit)

class B(Reform):
    def apply(self): self.modify_parameters(deduction)

class Both(Reform):
    def apply(self):
        self.modify_parameters(credit)
        self.modify_parameters(deduction)

class OnlyVariables(Reform):
    def apply(self): self.neutralize_variable("wic")

def situation(year):
    both = {"members": ["adult", "child"]}
    return {
        "people": {"adult": {"age": {year: 40}, "employment_income": {year: 90000}}, "child": {"age": {year: 5}}},
        "families": {"f": both}, "tax_units": {"t": both}, "spm_units": {"s": both},
        "marital_units": {"m": {"members": ["adult"]}, "n": {"members": ["child"]}},
        "households": {"h": {**both, "state_code": {year: "TX"}}},
    }

def show(label, simulation, year="2026"):
    p = simulation.tax_benefit_system.parameters(f"{year}-01-01").gov.irs
    out[label] = [float(p.credits.ctc.amount.base.amounts[0]), float(p.deductions.standard.amount.SINGLE), round(float(simulation.calculate("ctc", year)[0]), 2), round(float(simulation.calculate("income_tax", year)[0]), 2)]
    print(label, out[label], flush=True)

def timed(label, work):
    gc.collect(); gc.freeze()
    start = time.process_time()
    result = work()
    out["seconds " + label] = round(time.process_time() - start, 1)
    print("seconds", label, out["seconds " + label], flush=True)
    return result

timed("tree.clone", lambda: system.parameters.clone())
timed("deep copy", lambda: deepcopy_without_reads(system.parameters))
timed("build, one value by from_dict", lambda: Reform.from_dict({"gov.irs.credits.ctc.amount.base[0].amount": {"2026-01-01": 5000}})(system))
timed("build, variables only", lambda: OnlyVariables(system))
a = timed("build, one modifier", lambda: A(system))
show("current law", Simulation(situation=situation("2026")))
show("A held, B applied", Simulation(tax_benefit_system=a, reform=B, situation=situation("2026")))
del a; gc.collect()
show("one reform with both calls, held", Simulation(tax_benefit_system=Both(system), situation=situation("2026")))
gc.collect()
show("(A, B) given as a tuple", Simulation(reform=(A, B), situation=situation("2026")))
gc.collect()
switch = {"gov.contrib.states.tx.rebate.in_effect": {"2027-01-01.2027-12-31": True}, "gov.irs.credits.ctc.amount.base[0].amount": {"2026-01-01": 5000}}
show("switch and value by from_dict, held", Simulation(tax_benefit_system=Reform.from_dict(switch)(system), situation=situation("2027")), "2027")
gc.collect()
show("switch and value by from_dict, given", Simulation(reform=Reform.from_dict(switch), situation=situation("2027")), "2027")
print("RESULT " + json.dumps(out), flush=True)
"""


def test_us_ran(us, capsys):
    with capsys.disabled():
        print("\nUS MODEL\n" + us[1])
    assert us[0], us[1]


def test_us_second_reform_on_a_held_reform(us):
    # 5,000 for the child, 40,000 deduction: head of household is not single, so tax falls by 2,800.
    assert us[0]["A held, B applied"][:3] == [5000, 40000, 5000]


def test_us_one_reform_with_both_calls(us):
    assert us[0]["one reform with both calls, held"][:3] == [5000, 40000, 5000]


def test_us_switch_that_adds_a_structural_reform(us):
    assert us[0]["switch and value by from_dict, held"][0] == 5000
    assert us[0]["switch and value by from_dict, held"] == us[0]["switch and value by from_dict, given"]
