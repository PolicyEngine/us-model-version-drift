"""A raise inside ``released``, a formula that raises in a branch,
``release_branch`` on a main simulation, and the memory table measured again."""

import os
import subprocess
import sys

import numpy as np
import policyengine_us
from policyengine_core.simulations import Simulation as Core
from policyengine_us import Simulation
from policyengine_us.tools import period_branch as pb

HERE = os.path.abspath(sys.argv[0])
W = HERE.split("/out/check/")[0]
core = [p for p in sys.path if "/runtime/core-" in p][0]
print("core", core, flush=True)
path = f"{W}/repo/policyengine_us/tests/core/test_released_temporary_branches.py"
T = {"__name__": "table"}
exec(compile(open(path).read(), path, "exec"), T)
held, household = T["arrays_held"], T["household"]
YEAR, AGI = 2026, "adjusted_gross_income"


def small():
    return Simulation(situation=household("TX", {"person": {"age": 40, "employment_income": 30_000}}))


def raising(how):
    s = small()
    try:
        with how(s.temporary_branch("trial")) as branch:
            branch.calculate(AGI, YEAR)
            raise ZeroDivisionError
    except ZeroDivisionError:
        pass
    return len(held(branch)), list(s.branches)


print("RAISE released as it is: arrays left", raising(pb.released), flush=True)
source = open(pb.__file__).read()
old = "            yield branch\n    finally:\n        if branch is not None:\n            release_branch(branch)"
assert source.count(old) == 1
space = {"__name__": pb.__name__}
exec(compile(source.replace(old, "            yield branch\n    except ():\n        raise\n    else:\n        if branch is not None:\n            release_branch(branch)"), "broken", "exec"), space)
print("RAISE released with the break no test catches: arrays left", raising(space["released"]), flush=True)

s = small()
want = small().calculate("household_net_income", YEAR)
run = Core._run_formula
gone = []


def failing(self, variable, *a, **k):
    if self is not s and variable.name == "income_tax":
        gone.append(self)
        raise ZeroDivisionError
    return run(self, variable, *a, **k)


Core._run_formula = failing
try:
    s.calculate("marginal_tax_rate", YEAR)
    print("FORMULA did not raise")
except ZeroDivisionError:
    print("FORMULA raised in", [b.branch_name for b in gone], "| open frames", [len(b._open_frames or ()) for b in gone], "| arrays", [len(held(b)) for b in gone], "| branches left", list(s.branches))
finally:
    Core._run_formula = run
print("FORMULA afterwards the simulation is right:", np.array_equal(s.calculate("household_net_income", YEAR), want), np.array_equal(s.calculate("marginal_tax_rate", YEAR), small().calculate("marginal_tax_rate", YEAR)), flush=True)

s = small()
s.calculate(AGI, YEAR)
before = len(held(s))
pb.release_branch(s)
print("MAIN release_branch(simulation): arrays before", before, "after", len(held(s)), flush=True)

orig = f"{W}/tmp/orig"
os.makedirs(orig, exist_ok=True)
subprocess.run(f"git -C {W}/repo archive HEAD | tar -x -C {orig}", shell=True, check=True)
script = f"{W}/out/scripts/measure.py"
for tree in (orig, f"{W}/repo"):
    for variable in ("household_net_income", "marginal_tax_rate"):
        code = f"import sys,runpy; sys.path[:0]=['{core}','{tree}']; sys.argv=['{script}']; runpy.run_path('{script}', run_name='__main__')"
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], env=dict(os.environ, TREE=tree, MODE="trace", VARIABLE=variable), capture_output=True, text=True)
        print("MEASURE", os.path.basename(tree), variable, done.returncode)
        print("\n".join(l for l in done.stdout.splitlines() if "removed branch " not in l), done.stderr[-600:], flush=True)
