"""The base, the change, and the change with a live epoch, on one machine."""

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

TREE = Path("/w/core-tree")
BASE = "d47c58357a4c269eae9bdb4e3ab5526b73c16953"
OWN = [
    "tests/core/test_dropped_branches.py",
    "tests/core/test_frames_results.py",
    "tests/core/test_reform_application_results.py",
    "tests/core/test_simulation_get_branch_results.py",
    "tests/core/test_branch_input_fixed_point.py",
    "tests/core/test_branch_input_fixed_point_property.py",
    "tests/core/test_branch_input_reruns.py",
    "tests/core/test_temporary_branch.py",
]

COMMON = '''
import gc, json, random, sys, time
from weakref import ref
import numpy as np
from policyengine_core.country_template import CountryTaxBenefitSystem, Simulation
from policyengine_core.country_template.entities import Person
from policyengine_core.periods import MONTH, period
from policyengine_core.variables import Variable
JAN, FEB = "2022-01", "2022-02"
SITUATION = {"persons": {"ann": {"salary": {JAN: 4000}}, "bob": {}},
             "households": {"full": {"parents": ["ann", "bob"]}, "empty": {}}}

def variable(name, formula=None):
    attributes = {"value_type": float, "entity": Person,
                  "definition_period": MONTH, "label": name}
    if formula is not None:
        attributes["formula"] = formula
    return type(name, (Variable,), attributes)
'''

RANDOM = COMMON + '''
COLLECT = sys.argv[1] == "collect"
programs, runs = {}, {}

def execute(name, person, month):
    runs[name] = runs.get(name, 0) + 1
    if sum(runs.values()) > 1500:
        raise RuntimeError('too many runs')
    simulation = person.simulation
    slots, total, last = {0: simulation}, np.zeros(person.count), np.array([3.0, 4.0])
    for op, *rest in programs[name]:
        if op == "open":
            source, target, label = rest
            if source in slots:
                slots[target] = slots[source].get_branch(label)
        elif op == "clone":
            source, target = rest
            if source in slots:
                slots[target] = slots[source].clone()
        elif op == "put":
            slot, what, rule = rest
            if slot in slots and slots[slot] is not simulation:
                amount = {"fixed": np.array([50.0, 60.0]), "last": last,
                          "count": np.full(2, 1.0 * runs[name]),
                          "parity": np.full(2, 1.0 + runs[name] % 2)}[rule]
                slots[slot].set_input(what, month, amount)
        elif op == "calc":
            slot, what = rest
            if slot in slots:
                last = np.asarray(slots[slot].calculate(what, month), dtype=float)
                total = total + last
        elif op == "own":
            total = total + person(rest[0], month)
        elif op == "drop":
            slot, label = rest
            if slot in slots:
                slots[slot].branches.pop(label, None)
        elif op == "forget":
            if rest[0]:
                slots.pop(rest[0], None)
        elif op == "register":
            slot, label, other = rest
            if slot in slots and other in slots:
                slots[slot].branches[label] = slots[other]
        if COLLECT:
            gc.collect()
    slots.clear()
    if COLLECT:
        gc.collect()
    return total

def make(names, rng):
    program = []
    for _ in range(rng.randint(3, 9)):
        op = rng.choice(["open", "open", "clone", "put", "put", "calc", "calc", "calc",
                         "own", "drop", "drop", "forget", "register"])
        a, b = rng.randint(0, 2), rng.randint(1, 3)
        label = rng.choice(["x", "y"])
        what = rng.choice(names)
        program.append({
            "open": (op, a, b, label), "clone": (op, a, b),
            "put": (op, b, rng.choice(["wage", "cap", "half"]),
                    rng.choice(["fixed", "fixed", "last", "count", "parity"])),
            "calc": (op, rng.randint(0, 3), what), "own": (op, what),
            "drop": (op, a, label), "forget": (op, b),
            "register": (op, a, label, b)}[op])
    return program

def named(name):
    def formula(person, month):
        return execute(name, person, month)
    return formula

def half(person, month):
    return person("wage", month) / 2 + 5

def cap(person, month):
    return np.full(person.count, 100.0)

def capped(person, month):
    return np.minimum(person("half", month), person("cap", month))

system = CountryTaxBenefitSystem()
system.add_variables(
    variable("wage"),
    variable("half", half),
    variable("cap", cap),
    variable("capped", capped),
    variable("inner", named("inner")), variable("middle", named("middle")),
    variable("outer", named("outer")))
plain = ["wage", "half", "cap", "capped"]
gc.collect(); gc.freeze()
found = []
for seed in range(int(sys.argv[2])):
    rng = random.Random(seed)
    programs.clear(); runs.clear()
    programs["inner"] = make(plain, rng)
    programs["middle"] = make([*plain, "inner"], rng)
    programs["outer"] = make([*plain, "middle", "inner"], rng)
    simulation = Simulation(tax_benefit_system=system, situation=SITUATION)
    simulation.set_input("wage", JAN, np.array([4000.0, 0.0]))
    if seed % 3 == 0:
        kept = simulation.get_branch("x")
    if seed % 5 == 0:
        simulation.make_read_only()
    outcome = []
    for _ in range(2):
        try:
            value = simulation.calculate("outer", JAN).tolist()
        except Exception as error:
            value = type(error).__name__ + str(error)[:80]
        outcome.append([value, dict(sorted(runs.items())), sorted(
            name for name in ("inner", "middle", "outer", *plain)
            if simulation.get_array(name, JAN) is not None)])
    kept = None
    found.append(outcome)
print(json.dumps(found))
'''

PUT_BACK = COMMON + '''
calls = []
def from_parent(person, month):
    calls.append(1)
    return person.simulation.parent_branch.calculate("income_tax", month)
system = CountryTaxBenefitSystem()
system.add_variables(variable("from_parent", from_parent))
simulation = Simulation(tax_benefit_system=system, situation=SITUATION)
branch = simulation.get_branch("child")
branch.calculate("from_parent", JAN)
saved = vars(simulation).copy()
simulation.drop_computed_arrays()
vars(simulation).clear(); vars(simulation).update(saved)
calls.clear()
out = []
for _ in range(3):
    value = branch.calculate("from_parent", FEB).tolist()
    out.append([value, len(calls)])
print(json.dumps([out, branch.get_array("from_parent", FEB) is not None]))
'''

TIME = COMMON + '''
names = [f"item_{number}" for number in range(300)]
def item(person, month):
    return person("salary", month) + 1
def total(person, month):
    return sum(person(name, month) for name in names)
def from_branch(person, month):
    branch = person.simulation.get_branch("one")
    return sum(branch.calculate(name, month) for name in names)
def again(person, month):
    branch = person.simulation.get_branch("one")
    return sum(branch.calculate("item_1", month) for _ in range(3000))
def stale(person, month):
    with person.simulation.temporary_branch("one") as branch:
        branch.calculate("item_1", month)
        branch.set_input("salary", month, np.array([4000.0, 0.0]) + 0)
        branch.set_input("salary", month, np.array([4000.0, 1.0]))
        return sum(branch.calculate(name, month) for name in names)
system = CountryTaxBenefitSystem()
system.add_variables(*(variable(name, item) for name in names),
    variable("total", total), variable("from_branch", from_branch),
    variable("again", again), variable("stale", stale))
found = {}
for name, depth in (("total", 0), ("total", 1), ("total", 3), ("from_branch", 0), ("again", 0), ("stale", 0)):
    best = 9e9
    for _ in range(15):
        simulation = Simulation(tax_benefit_system=system, situation=SITUATION)
        for level in range(depth):
            simulation = simulation.get_branch(f"level_{level}")
        start = time.perf_counter()
        simulation.calculate(name, JAN)
        best = min(best, time.perf_counter() - start)
    found[f"{name} {depth}"] = round(1000 * best, 2)
print(json.dumps(found))
'''

LARGE = COMMON + '''
SIZE, BRANCHES = int(sys.argv[1]), 30
held = [[] for _ in range(int(sys.argv[2]))]
names = [f"item_{number}" for number in range(SIZE)]
def item(person, month):
    return person("salary", month) + 1
alive, counts, full = [], [], []
gc.callbacks.append(lambda phase, info: full.append(1) if phase == "stop" and info["generation"] == 2 else None)
def many(person, month):
    total = np.zeros(person.count)
    for number in range(BRANCHES):
        with person.simulation.temporary_branch("trial") as branch:
            branch.set_input("salary", month, np.full(person.count, 1.0 * number))
            for name in names:
                total += branch.calculate(name, month)
        alive.append(ref(branch))
        del branch
        counts.append(sum(link() is not None for link in alive))
    return total
system = CountryTaxBenefitSystem()
system.add_variables(*(variable(name, item) for name in names),
    variable("many", many))
simulation = Simulation(tax_benefit_system=system, situation=SITUATION)
gc.collect(); full.clear()
start = time.perf_counter()
simulation.calculate("many", JAN)
print(json.dumps({"most alive": max(counts), "of": BRANCHES, "full collections": len(full),
    "seconds": round(time.perf_counter() - start, 2), "ballast": len(held)}))
'''


US = '''
import json, sys, time, traceback
import numpy as np
from policyengine_us import Simulation
from policyengine_us.model_api import *
from policyengine_core.simulations import Simulation as CoreSimulation, _frames
AGI, PUBLIC, REPORTED = "adjusted_gross_income", "social_security_retirement", "social_security_retirement_reported"
HIGHER = np.array([32_000.0, 0.0])
calls, evaluations = [], [0]
physical = CoreSimulation._calculate

def counting(self, *args, **kwargs):
    evaluations[0] += 1
    return physical(self, *args, **kwargs)

CoreSimulation._calculate = counting

def situation(name):
    people = {"old": {"age": {"2026": 70}, name: {"2026": 20_000}, "employment_income": {"2026": 40_000}},
              "young": {"age": {"2026": 30}, "employment_income": {"2026": 10_000}}}
    def units(**extra):
        return {f"unit_{person}": {"members": [person], **extra} for person in people}
    return {"people": people, "tax_units": units(), "spm_units": units(), "families": units(),
            "marital_units": units(), "households": units(state_code={"2026": "TX"})}

def made(name, formula):
    return type(name, (Variable,), {"value_type": float, "entity": Person, "definition_period": YEAR,
                                    "label": name, "formula": formula})

def on_new_branch(written, result):
    def formula(person, period, parameters):
        calls.append(1)
        person.tax_unit(AGI, period)
        with person.simulation.temporary_branch("more_benefits") as branch:
            branch.set_input(written, period, HIGHER)
            return branch.calculate(result, period, map_to="person")
    return formula

def on_kept_branch(written, low_level):
    def formula(person, period, parameters):
        calls.append(1)
        branch = person.simulation.get_branch("kept")
        before = branch.calculate(AGI, period, map_to="person")
        if low_level:
            branch.get_holder(written)._set(period, HIGHER, branch.branch_name, is_input=True)
        else:
            branch.set_input(written, period, HIGHER)
        return before
    return formula

def from_parent(written):
    def formula(person, period, parameters):
        calls.append(1)
        parent = person.simulation.parent_branch
        before = parent.calculate(AGI, period, map_to="person")
        parent.set_input(written, period, HIGHER)
        return before
    return formula

def parent_agi(person, period, parameters):
    calls.append(1)
    return person.simulation.parent_branch.calculate(AGI, period, map_to="person")

def arm_agi(person, period, parameters):
    calls.append(1)
    return person.simulation.baseline.calculate(AGI, period, map_to="person")

VARIABLES = [made("parent_agi", parent_agi), made("arm_agi", arm_agi)]
for label, written in (("public", PUBLIC), ("reported", REPORTED)):
    VARIABLES += [made(f"new_{label}", on_new_branch(written, AGI)),
                  made(f"net_{label}", on_new_branch(written, "household_net_income")),
                  made(f"kept_{label}", on_kept_branch(written, False)),
                  made(f"raw_{label}", on_kept_branch(written, True)),
                  made(f"parent_{label}", from_parent(written))]

class adds(Reform):
    def apply(self):
        for variable in VARIABLES:
            self.add_variable(variable)

def epochs(simulation):
    track = getattr(_frames, "_tracks", {}).get(simulation)
    return [simulation._input_epoch, None if track is None else track.epoch]

def measured(simulation, name):
    calls.clear(); evaluations[0] = 0
    start = time.perf_counter()
    value = np.asarray(simulation.calculate(name, 2026), dtype=float).round(1).tolist()
    took = time.perf_counter() - start
    return {"value": value, "runs": len(calls), "stored": simulation.get_array(name, 2026) is not None,
            "evaluations": evaluations[0], "seconds": round(took, 2)}

def show(case, build):
    try:
        found = build()
    except Exception as error:
        found = {"error": type(error).__name__ + ": " + str(error)[:200]}
        print(traceback.format_exc()[-1200:], file=sys.stderr)
    print("CASE " + json.dumps([case, found]), flush=True)

for style, entered in (("entered public", PUBLIC), ("entered reported", REPORTED)):
    for label in ("public", "reported"):
        for kind in ("new", "net", "kept", "raw"):
            show(f"{style}, {kind} {label}", lambda: measured(
                Simulation(situation=situation(entered), reform=adds), f"{kind}_{label}"))
        def child():
            simulation = Simulation(situation=situation(entered), reform=adds)
            return measured(simulation.get_branch("child"), f"parent_{label}")
        show(f"{style}, child sets parent {label}", child)

        def both_arms():
            simulation = Simulation(situation=situation(entered), reform=adds)
            branch = simulation.get_branch("child")
            first = [measured(simulation, "arm_agi"), measured(branch, "parent_agi")]
            written = PUBLIC if label == "public" else REPORTED
            for one in (simulation, simulation.baseline):
                one.set_input(written, 2026, HIGHER)
            branch.delete_arrays("parent_agi")
            simulation.delete_arrays("arm_agi")
            second = [measured(simulation, "arm_agi"), measured(branch, "parent_agi")]
            return {"first": first, "second": second, "arm epochs": epochs(simulation.baseline),
                    "parent epochs": epochs(simulation)}
        show(f"{style}, input changed between calculations {label}", both_arms)

    def built_in(reform):
        def build():
            simulation = Simulation(situation=situation(entered), reform=reform)
            found = {}
            for step in ("first", "after"):
                for name in ("household_net_income", "marginal_tax_rate", "income_tax_without_social_security"):
                    found[f"{step} {name}"] = measured(simulation, name)
                if step == "first":
                    arm = getattr(simulation, "baseline", None)
                    for one in (simulation, *([] if arm is None else [arm])):
                        one.set_input(PUBLIC, 2026, HIGHER)
            return found
        return build
    show(f"{style}, built in, no reform", built_in(None))
    show(f"{style}, built in, reform", built_in(
        {"gov.irs.credits.ctc.amount.adult_dependent": {"2026-01-01.2100-12-31": 600}}))
'''

DROPS = '''class _DropEpochs(dict):
    """Drops by track; a country package may still name the simulation itself."""

    def setdefault(self, key, default=None):
        if not isinstance(key, _SimulationTrack):
            key = _track(key)
        key.epoch  # Remember the number for when the simulation is gone.
        return super().setdefault(key, default)


'''
US_COMMIT = "ffd511ce3ff2bae6f0f3f0626a14fd0b15d713c6"
US_TESTS = ["policyengine_us/tests/core/test_social_security_real_core.py",
            "policyengine_us/tests/core/test_released_temporary_branches.py"]


def git(*words):
    subprocess.run(["git", "-C", str(TREE), *words], check=True, timeout=300)


@pytest.fixture(scope="module")
def trees():
    base, repaired = Path("/w/base-tree"), Path("/w/repaired-tree")
    if not base.exists():
        git(
            "fetch", "-q", "--depth", "1",
            "https://github.com/PolicyEngine/policyengine-core", BASE,
        )
        git("worktree", "add", "-q", "--detach", str(base), BASE)
        git("worktree", "add", "-q", "--detach", str(repaired), "HEAD")
        path = repaired / "policyengine_core/simulations/_frames.py"
        text = path.read_text()
        for old, new in (
            ('__slots__ = ("epoch", ', '__slots__ = ("_epoch", '),
            (
                "    @property\n    def _inputs_set(self) -> int:\n",
                "    @property\n    def epoch(self) -> int:\n"
                "        simulation = self.simulation()\n"
                "        if simulation is not None:\n"
                "            self._epoch = simulation._input_epoch\n"
                "        return self._epoch\n\n"
                "    @epoch.setter\n    def epoch(self, number: int) -> None:\n"
                "        self._epoch = number\n\n"
                "    @property\n    def _inputs_set(self) -> int:\n",
            ),
        ):
            assert text.count(old) == 1
            text = text.replace(old, new)
        for old, new in (
            ("class _Registrations(set):", DROPS + "class _Registrations(set):"),
            ("self.drop_epochs = {}", "self.drop_epochs = _DropEpochs()"),
        ):
            assert text.count(old) == 1
            text = text.replace(old, new)
        path.write_text(text)
    return {"base": base, "change": TREE, "repaired": repaired}


def run(tree, code, *words, timeout=600):
    env = {**os.environ, "PYTHONPATH": str(tree), "PYTHONDONTWRITEBYTECODE": "1"}
    script = Path(f"/w/script_{abs(hash(code))}.py")
    script.write_text(code)
    done = subprocess.run(
        [sys.executable, "-W", "ignore", str(script), *map(str, words)],
        cwd=tree, env=env, capture_output=True, text=True, timeout=timeout,
    )
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout.strip().splitlines()[-1])


def test_new_tests_without_the_change(trees, capsys):
    new = "tests/core/test_dropped_branches.py"
    (trees["base"] / new).write_text((TREE / new).read_text())
    for name, files in (("base", [new]), ("repaired", OWN)):
        tree = trees[name]
        env = {**os.environ, "PYTHONPATH": str(tree), "PYTHONDONTWRITEBYTECODE": "1"}
        done = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--no-header", "-rfE", "--tb=no", *files],
            cwd=tree, env=env, capture_output=True, text=True, timeout=900,
        )
        lines = [line[:170] for line in done.stdout.splitlines() if line.startswith(("FAILED", "ERROR")) or "passed" in line or "failed" in line]
        with capsys.disabled():
            print(f"\nPAIRED tests {name}: " + " | ".join(lines))


def test_put_back(trees, capsys):
    with capsys.disabled():
        for name, tree in trees.items():
            print(f"\nPAIRED put back {name}: {run(tree, PUT_BACK)}")


def test_random_programs(trees, capsys):
    count = 400
    keys = [("base", "plain"), ("change", "plain"), ("change", "collect"), ("repaired", "collect")]
    with ThreadPoolExecutor(max_workers=4) as pool:
        found = pool.map(lambda key: run(trees[key[0]], RANDOM, key[1], count, timeout=1000), keys)
        results = dict(zip(keys, found, strict=True))
    base = results["base", "plain"]
    with capsys.disabled():
        reruns = sum(outcome[0][1].get("outer", 0) > 1 for outcome in base)
        kept = sum("outer" in outcome[0][2] for outcome in base)
        errors = sum(isinstance(outcome[0][0], str) for outcome in base)
        print(f"\nPAIRED random: {count} programs, {reruns} rerun, {kept} kept, {errors} raise")
        for key, found in results.items():
            different = [n for n, (one, two) in enumerate(zip(base, found, strict=True)) if one != two]
            values = [n for n in different if [step[0] for step in base[n]] != [step[0] for step in found[n]]]
            print(f"PAIRED random {key}: {len(different)} differ, {len(values)} in value, first {different[:5]}")
            for n in different[:3]:
                print(f"  seed {n}: base {base[n]} here {found[n]}")


def test_time(trees, capsys):
    best = {name: {} for name in trees}
    for _ in range(4):
        for name, tree in trees.items():
            for case, took in run(tree, TIME).items():
                best[name][case] = min(took, best[name].get(case, 9e9))
    with capsys.disabled():
        for name, found in best.items():
            print(f"\nPAIRED ms {name}: {found}")


def test_large_branches(trees, capsys):
    with capsys.disabled():
        for size, ballast in ((300, 0), (3000, 0), (3000, 3_000_000)):
            for name in ("base", "change"):
                print(f"\nPAIRED large {size} variables {name}: {run(trees[name], LARGE, size, ballast)}")


def test_us_model(trees, capsys):
    us = Path("/w/us-probe")
    subprocess.run(["git", "init", "-q", str(us)], check=True)
    subprocess.run(
        ["git", "-C", str(us), "fetch", "-q", "--depth", "1",
         "https://github.com/PolicyEngine/policyengine-us", US_COMMIT],
        check=True, timeout=600,
    )
    subprocess.run(["git", "-C", str(us), "checkout", "-q", "FETCH_HEAD"], check=True)
    script = Path("/w/us_cases.py")
    script.write_text(US)

    def go(job):
        name, words, limit = job
        env = {**os.environ, "PYTHONPATH": f"{trees[name]}:{us}", "PYTHONDONTWRITEBYTECODE": "1"}
        try:
            done = subprocess.run([sys.executable, "-W", "ignore", *words], cwd=us, env=env,
                                  capture_output=True, text=True, timeout=limit)
            return done.returncode, done.stdout, done.stderr
        except subprocess.TimeoutExpired as error:
            return "time ran out", (error.stdout or b"").decode(), (error.stderr or b"").decode()

    names = list(trees)
    with ThreadPoolExecutor(max_workers=3) as pool:
        found = dict(zip(names, pool.map(go, [(name, [str(script)], 1200) for name in names]), strict=True))
    cases = {name: dict(json.loads(line[5:]) for line in out.splitlines() if line.startswith("CASE "))
             for name, (_, out, _) in found.items()}
    with capsys.disabled():
        for name, (code, out, err) in found.items():
            print(f"\nPAIRED US {name}: code {code}, {len(cases[name])} cases")
            if err:
                print("   stderr: " + err[-1500:])
        for case in cases["base"] | cases["change"]:
            print(f"PAIRED US case {case}")
            for name in names:
                print(f"    {name}: {json.dumps(cases[name].get(case))}")

    jobs = [(name, ["-m", "pytest", "-q", "--no-header", "-rfE", "--tb=line", "-p", "no:cacheprovider", test], 700)
            for test in US_TESTS for name in ("base", "change")]
    with ThreadPoolExecutor(max_workers=2) as pool:
        ran = list(pool.map(go, jobs))
    with capsys.disabled():
        for (name, words, _), (code, out, err) in zip(jobs, ran, strict=True):
            lines = [line[:200] for line in out.splitlines() if line.startswith(("FAILED", "ERROR")) or " passed" in line or " failed" in line]
            print(f"\nPAIRED US tests {name} {words[-1].split('/')[-1]}: code {code}: " + " | ".join(lines[-12:]) + ("" if lines else out[-400:] + err[-400:]))
