"""Follow-up checks: copying a simulation, core's tools, the current-law copy,
and whether a formula's result is its branch's own array."""

import copy
import functools
import os
import pickle
import sys

import numpy as np
import policyengine_us
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation as Core
from policyengine_us import Simulation
from policyengine_us.tools import period_branch as pb

print("core", [p for p in sys.path if "/runtime/core-" in p][0], flush=True)
REPO = policyengine_us.__file__.rsplit("/", 2)[0]
path = f"{REPO}/policyengine_us/tests/core/test_released_temporary_branches.py"
T = {"__name__": "table"}
exec(compile(open(path).read(), path, "exec"), T)
YEAR = 2026
held, FORMULAS, household = T["arrays_held"], T["FORMULAS"], T["household"]
situation = FORMULAS["Medicaid adult group"][0]
HNI = "household_net_income"


def attempt(f):
    try:
        return str(f())[:300]
    except BaseException as e:
        return f"{type(e).__name__}: {str(e)[:120]}"


for trace in (False, True):
    fresh = Simulation(situation=situation, trace=trace)
    print("deepcopy before any calculation, trace", trace, "|", attempt(lambda: type(copy.deepcopy(fresh)).__name__))
    print("pickle before any calculation, trace", trace, "|", attempt(lambda: len(pickle.dumps(fresh)) > 0), flush=True)

want = Simulation(situation=situation).calculate(HNI, YEAR)
out = {}
s = Simulation(situation=situation, trace=True)
out["traced"] = np.array_equal(s.calculate(HNI, YEAR), want)
out["log lines"] = attempt(lambda: len(s.tracer.computation_log.lines()))
s = Simulation(situation=situation)
with s.count_calculations(peak_memory=True) as counts:
    out["counted"] = np.array_equal(s.calculate(HNI, YEAR), want)
rows = counts.to_dict()["formulas"]
out["count rows"] = (len(rows), len({r["branch"] for r in rows}))
s = Simulation(situation=situation, trace=True)
with s.record_dependencies() as r:
    out["recorded while traced"] = np.array_equal(s.calculate(HNI, YEAR), want)
out["recorded keys"] = len(r.record().keys)
out["trace back on"] = s.trace
s2 = Simulation(situation=situation)
s2.calculate(HNI, YEAR)
out["clone"] = np.array_equal(s2.clone().calculate(HNI, YEAR), want)
raised = np.array([9_500.0, 4_500.0, 500.0])
W = "employment_income_before_lsr"
s2.set_input(W, YEAR, raised)
s3 = Simulation(situation=situation)
s3.set_input(W, YEAR, raised)
out["set_input after"] = np.array_equal(s2.calculate(HNI, YEAR), s3.calculate(HNI, YEAR))
s2.make_read_only()
out["read-only after"] = np.array_equal(s2.calculate("marginal_tax_rate", YEAR), s3.calculate("marginal_tax_rate", YEAR))
print("TOOLS", out, flush=True)

# The current-law copy of a reform simulation, which a declared call makes
# read-only: branches opened in it are not registered.
CUT = {"gov.irs.income.bracket.rates.2": {"2026-01-01.2100-12-31": 0.10}}
LSR = {**CUT, "gov.simulation.labor_supply_responses.elasticities.income": {"2026-01-01.2100-12-31": -0.05}}
for label, changes in (("cut", CUT), ("response", LSR)):
    s = Simulation(situation=household("VA", T["THREE_GENERATIONS"]), reform=Reform.from_dict(changes, country_id="us"))
    made, real, calculate = [], Core.get_branch, Core._calculate

    @functools.wraps(real)
    def noted(self, name="branch", clone_system=False):
        known = self.branches.get(name)
        b = real(self, name, clone_system)
        if b is not known and b is not self:
            made.append((self, name, b))
        return b

    seen = {}

    @functools.wraps(calculate)
    def last(self, *a, **k):
        result = calculate(self, *a, **k)
        if self is s and s._calculations_in_flight == 1:
            seen.clear()
            for parent, name, b in made:
                if parent.branches.get(name) is not b and held(b):
                    where = f"{'read-only ' if parent.read_only else ''}{parent.branch_name}/{name}"
                    seen[where] = seen.get(where, 0) + 1
        return result

    Core.get_branch, Core._calculate = noted, last
    try:
        s.calculate(HNI, YEAR)
        a = dict(seen)
        s.baseline.calculate(HNI, YEAR)
        copy_read_only = s.baseline.read_only
    finally:
        Core.get_branch, Core._calculate = real, calculate
    print("CURRENT LAW", label, "| opened", len(made), "| copy read-only", copy_read_only, "| unregistered and holding arrays", a, flush=True)

# Is the formula's result the branch's own array?
real_release = pb.release_branch
for name in ("SSI state supplement", "Missouri TANF", "New York itemizing before 2018", "behavioral response measurements"):
    where, variable, when, _, changes = FORMULAS[name]
    s = Simulation(situation=where, reform=None)
    run, stores, found = Core._run_formula, [], {}

    def noting(branch):
        stores.append({id(a) for p in branch.populations.values() for h in p._holders.values() for a in h._memory_storage._arrays.values()} | {id(a) for a in branch._fast_cache.values()})
        keep.extend(a for p in branch.populations.values() for h in p._holders.values() for a in h._memory_storage._arrays.values())
        keep.extend(branch._fast_cache.values())
        real_release(branch)

    keep = []

    @functools.wraps(run)
    def running(self, var, *a, **k):
        n = len(stores)
        result = run(self, var, *a, **k)
        if len(stores) > n and any(id(result) in ids for ids in stores[n:]):
            found[var.name] = "own array"
        return result

    pb.release_branch, Core._run_formula = noting, running
    try:
        s.calculate(variable, when)
    finally:
        pb.release_branch, Core._run_formula = real_release, run
    kept = s.__dict__.get("_behavioral_response_measurements") or {}
    ids = set().union(*stores)
    print("RESULT", name, found, {k: id(v) in ids for m in kept.values() for k, v in m.items()}, flush=True)
