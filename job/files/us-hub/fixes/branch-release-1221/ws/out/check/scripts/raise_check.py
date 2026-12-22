"""A formula that raises inside each formula's own temporary branch, and the
break that empties the shared current-law copy."""

import os
import runpy
import sys

import numpy as np
import pytest
import policyengine_us
from policyengine_core.simulations import Simulation as Core
from policyengine_us import Simulation
from policyengine_us.tools import period_branch as pb

W = os.path.abspath(sys.argv[0]).split("/out/check/")[0]
print("core", [p for p in sys.path if "/runtime/core-" in p][0], flush=True)
path = f"{W}/repo/policyengine_us/tests/core/test_released_temporary_branches.py"
T = {"__name__": "table"}
exec(compile(open(path).read(), path, "exec"), T)
held, FORMULAS = T["arrays_held"], T["FORMULAS"]
run, get_branch = Core._run_formula, Core.get_branch
for name, (situation, variable, when, words, changes) in FORMULAS.items():
    for word in words:
        s = Simulation(situation=situation, reform=T["Reform"].from_dict(changes, country_id="us") if changes else None)
        made, armed = [], [True]

        def noted(self, label="branch", clone_system=False):
            b = get_branch(self, label, clone_system)
            if word in label:
                made.append((self, label, b))
            return b

        def failing(self, var, *a, **k):
            if armed[0] and any(self is b for _, _, b in made):
                armed[0] = False
                raise ZeroDivisionError(var.name)
            return run(self, var, *a, **k)

        Core.get_branch, Core._run_formula = noted, failing
        try:
            s.calculate(variable, when)
            outcome = "no raise"
        except ZeroDivisionError as error:
            outcome = f"raised in {error}"
        finally:
            Core.get_branch, Core._run_formula = get_branch, run
        left = [(len(held(b)), p.branches.get(n) is b) for p, n, b in made]
        again = s.calculate(variable, when)
        fresh = Simulation(situation=situation, reform=s.reform if False else (T["Reform"].from_dict(changes, country_id="us") if changes else None)).calculate(variable, when)
        print("RAISE", name, "|", word, "|", outcome, "| (arrays left, still registered)", left, "| later calculation right", np.array_equal(again, fresh), flush=True)

real = pb.release_branch


def too_much(branch):
    law = branch.__dict__.get("_current_law")
    copy = getattr(law, "simulation", None)
    real(branch)
    if copy is not None:
        real(copy)


pb.release_branch = too_much
status = pytest.main([path, "-q", "-k", "current_law_copy", "--tb=line", "-p", "no:cacheprovider", "-W", "ignore"])
pb.release_branch = real
print("CURRENT LAW break status", int(status), flush=True)
