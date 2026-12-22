"""Every state, on the original code and the changed code.

Checks after every calculation, at every depth, that a branch no longer in its
parent's branches holds no array, and compares every stored value between the
two trees bit for bit.
"""

import functools
import gc
import hashlib
import json
import os
import subprocess
import sys
import time

HERE = os.path.abspath(sys.argv[0])
W = HERE.split("/out/check/")[0]
MODE = os.environ.get("TREE_MODE")
OUT = f"{W}/out/check"
PART = int(os.environ.get("PART", "0"))

if not MODE:
    orig = f"{W}/tmp/orig"
    os.makedirs(orig, exist_ok=True)
    subprocess.run(f"git -C {W}/repo archive HEAD | tar -x -C {orig}", shell=True, check=True)
    core = [p for p in sys.path if "/runtime/core-" in p][0]
    print("core", core, flush=True)
    for mode, tree in (("changed", f"{W}/repo"), ("original", orig)):
        code = f"import sys,runpy; sys.path[:0]=['{core}','{tree}']; sys.argv=['{HERE}']; runpy.run_path('{HERE}', run_name='__main__')"
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], env=dict(os.environ, TREE_MODE=mode))
        print(mode, "ended", done.returncode, flush=True)
    a, b = (json.load(open(f"{OUT}/part{PART}-{m}.json")) for m in ("changed", "original"))
    values = different = 0
    for name in sorted(set(a["values"]) | set(b["values"])):
        x, y = a["values"].get(name), b["values"].get(name)
        if x is None or y is None:
            print("ONLY IN ONE TREE", name)
            continue
        values += len(y)
        wrong = [k for k in set(x) | set(y) if x.get(k) != y.get(k)]
        different += len(wrong)
        if wrong:
            print("DIFFERENT", name, len(wrong), wrong[:6])
    print("COMPARED", len(a["values"]), "cases,", values, "arrays,", different, "different")
    for mode, data in (("changed", a), ("original", b)):
        t = data["totals"]
        print(mode, json.dumps(t))
        for name, seen in data["holding"].items():
            if mode == "changed":
                print("  HOLDING", name, seen)
    sys.exit()

import numpy as np
import policyengine_us
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation as Core
from policyengine_us import Simulation

print(MODE, policyengine_us.__file__, flush=True)
gc.collect()
gc.freeze()
YEAR = 2026
STATES = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
KEPT = ("itemizing", "not_itemizing")


def situation(state, people, year=YEAR, **unit):
    d = lambda x: {k: v if isinstance(v, dict) else {str(year): v} for k, v in x.items()}
    names = list(people)
    return {
        "people": {n: d(p) for n, p in people.items()},
        "tax_units": {"t": {"members": names, **d(unit)}},
        "spm_units": {"s": {"members": names}},
        "families": {"f": {"members": names}},
        "households": {"h": {"members": names, **d({"state_code": state})}},
    }


FAMILY = {
    "aged": {"age": 68, "social_security_retirement": 7_000, "medicare_quarters_of_coverage": 40},
    "adult": {"age": 41, "employment_income": 23_000, "self_employment_income": 2_000},
    "teen": {"age": 19, "employment_income": 3_000, "is_disabled": True, "is_ssi_disabled": True},
    "child": {"age": 3, "is_ssi_disabled": True, "is_disabled": True},
}
ITEMIZERS = {
    "one": {"age": 66, "employment_income": 90_000, "charitable_cash_donations": 25_000, "long_term_capital_gains": 30_000, "deductible_mortgage_interest": 14_000, "social_security_retirement": 20_000},
    "two": {"age": 45, "self_employment_income": 40_000, "real_estate_taxes": 9_000},
    "child": {"age": 12},
}
FOREVER = "2026-01-01.2100-12-31"
CUT = {"gov.irs.income.bracket.rates.2": {FOREVER: 0.10}}
LSR = {
    **CUT,
    "gov.simulation.labor_supply_responses.elasticities.income": {FOREVER: -0.05},
    "gov.simulation.labor_supply_responses.elasticities.substitution.all": {FOREVER: 0.25},
    "gov.simulation.capital_gains_responses.elasticity": {FOREVER: -0.62},
}
WORK = []
for state in STATES:
    WORK.append((f"{state} family", situation(state, FAMILY), ["household_net_income", "marginal_tax_rate"], None, False))
    WORK.append((f"{state} itemizers", situation(state, ITEMIZERS), ["household_net_income", "marginal_tax_rate_on_capital_gains"], None, False))
for state in ("VA", "NY", "CA", "DE", "ID"):
    WORK.append((f"{state} itemizers, cut", situation(state, ITEMIZERS), ["household_net_income"], CUT, False))
    WORK.append((f"{state} itemizers, response", situation(state, ITEMIZERS), ["household_net_income"], LSR, False))
for state in ("VA", "NY", "MO", "CO", "IL", "KS", "DE"):
    WORK.append((f"{state} family, read-only", situation(state, FAMILY), ["household_net_income", "marginal_tax_rate"], None, True))
for state in ("NY", "AL", "VA"):
    WORK.append((f"{state} itemizers 2021", situation(state, ITEMIZERS, 2021), ["household_net_income"], None, False))
    WORK.append((f"{state} itemizers 2017", situation(state, ITEMIZERS, 2017), ["household_net_income"], None, False))
WORK = WORK[PART::2]
if os.environ.get("ONLY_CASES"):
    WORK = [w for w in WORK if any(o in w[0] for o in os.environ["ONLY_CASES"].split("|"))]


def arrays(sim):
    """Arrays in the holders, the fast cache and the measurements."""
    state = vars(sim)
    for population in state.get("populations", {}).values():
        for holder in population._holders.values():
            yield from holder._memory_storage._arrays.values()
    for key, value in state.items():
        if key in ("_fast_cache", "_behavioral_response_measurements", "_ltss_csra_resolved_cache", "_ltss_explicit_companion_override_masks"):
            wait = [value]
            while wait:
                v = wait.pop()
                if isinstance(v, np.ndarray):
                    yield v
                elif isinstance(v, dict):
                    wait += v.values()
                elif isinstance(v, (tuple, list)):
                    wait += v
        if key == "branch_overrides":
            yield from (v for _, _, v in value)


made, state = [], {"depth": 0, "case": None, "main": None}
get_branch, calculate, clone = Core.get_branch, Core._calculate, Core.clone
checks = {"after calculations": 0, "branch checks": 0, "deepest": 0, "branches": 0, "removed": 0, "clones outside get_branch": 0}
holding, inside = {}, []


@functools.wraps(get_branch)
def noted_get_branch(self, name="branch", clone_system=False):
    known = self.branches.get(name)
    inside.append(1)
    try:
        branch = get_branch(self, name, clone_system)
    finally:
        inside.pop()
    if branch is not known and branch is not self:
        made.append([self, name, branch, None])
        checks["branches"] += 1
    return branch


@functools.wraps(clone)
def noted_clone(self, *a, **k):
    if not inside and state["main"] is not None:
        checks["clones outside get_branch"] += 1
    return clone(self, *a, **k)


def depth_of(sim):
    n = 0
    while getattr(sim, "parent_branch", None) is not None:
        sim, n = sim.parent_branch, n + 1
    return n


def check(self, last):
    checks["after calculations"] += 1
    dead = set()
    for entry in made:
        parent, name, branch, empty = entry
        unregistered = parent.read_only and not (last and name not in KEPT and not name.startswith(("va_refundable", "va_non_refundable", "de_")))
        gone = id(parent) in dead or (parent.branches.get(name) is not branch and not unregistered)
        if not gone:
            continue
        dead.add(id(branch))
        if empty is True and not last:
            continue
        checks["branch checks"] += 1
        left = sum(1 for _ in arrays(branch))
        entry[3] = left == 0
        if left:
            path, p = [name], parent
            while p is not None:
                path.append(p.branch_name)
                p = getattr(p, "parent_branch", None)
            key = f"{state['case']}: {'/'.join(reversed(path))}"
            holding.setdefault(key, [0, 0, self.branch_name])
            holding[key][0] = max(holding[key][0], left)
            holding[key][1] = max(holding[key][1], sum(a.nbytes for a in arrays(branch)))
    checks["deepest"] = max(checks["deepest"], depth_of(self))
    if last:
        checks["removed"] += len(dead)


@functools.wraps(calculate)
def checking(self, *a, **k):
    result = calculate(self, *a, **k)
    main = state["main"]
    if main is not None and (MODE == "changed" or (self is main and main._calculations_in_flight == 1)):
        check(self, self is main and main._calculations_in_flight == 1)
    return result


def digest(array):
    values = np.asarray(array)
    raw = values.tobytes() if values.dtype.kind != "O" else repr(values.tolist()).encode()
    return f"{values.dtype}{values.shape}{hashlib.sha1(raw).hexdigest()[:16]}"


def stored(sim, path="", out=None, seen=None):
    out, seen = {} if out is None else out, set() if seen is None else seen
    if id(sim) in seen:
        return out
    seen.add(id(sim))
    for population in sim.populations.values():
        for name, holder in population._holders.items():
            for key, array in holder._memory_storage._arrays.items():
                out[f"{path}|{name}|{key}"] = digest(array)
    for name, branch in sim.branches.items():
        stored(branch, f"{path}/{name}", out, seen)
    return out


Core.get_branch, Core._calculate, Core.clone = noted_get_branch, checking, noted_clone
values, began = {}, time.time()
for name, inputs, variables, changes, read_only in WORK:
    sim = Simulation(situation=inputs, reform=Reform.from_dict(changes, country_id="us") if changes else None)
    if read_only:
        sim.make_read_only()
    made.clear()
    state.update(case=name, main=sim)
    year = 2021 if "2021" in name else 2017 if "2017" in name else YEAR
    results = {}
    try:
        for variable in variables:
            results[variable] = digest(sim.calculate(variable, year))
        results.update(stored(sim))
    except Exception as error:
        results["error"] = repr(error)[:300]
        print("ERROR", name, repr(error)[:300], flush=True)
    state["main"] = None
    values[name] = results
    del sim
    made.clear()
    if len(values) % 10 == 0:
        gc.collect()
        print(f"{len(values)}/{len(WORK)} {time.time() - began:.0f} s", flush=True)
json.dump({"values": values, "holding": holding, "totals": {**checks, "removed branches still holding arrays": len(holding)}}, open(f"{OUT}/part{PART}-{MODE}.json", "w"))
print(MODE, checks, "holding", len(holding), flush=True)
