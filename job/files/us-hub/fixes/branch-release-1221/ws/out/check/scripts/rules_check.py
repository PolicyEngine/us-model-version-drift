"""Try to break release_branch, released and open_temporarily, case by case.

Each case prints one line: OK or BAD, its name and what was seen.
"""

import copy
import functools
import gc
import pickle
import sys
import threading
import traceback
import types

import numpy as np
import policyengine_us
from policyengine_core.parameters import ParameterNode
from policyengine_core.reforms import Reform
from policyengine_core.simulations import Simulation as Core
from policyengine_core.taxbenefitsystems import TaxBenefitSystem
from policyengine_core.variables import Variable
from policyengine_core.entities import Entity
from policyengine_us import Simulation
from policyengine_us.tools import period_branch as pb
import policyengine_core

print("core", policyengine_core.__file__, flush=True)
REPO = policyengine_us.__file__.rsplit("/", 2)[0]
T = {"__name__": "table"}
path = f"{REPO}/policyengine_us/tests/core/test_released_temporary_branches.py"
exec(compile(open(path).read(), path, "exec"), T)
held, household, FORMULAS = T["arrays_held"], T["household"], T["FORMULAS"]
YEAR, AGI, WAGES = 2026, "adjusted_gross_income", "employment_income_before_lsr"
P = T["period"](YEAR)

PRUNE = (type, types.ModuleType, types.FunctionType, types.BuiltinFunctionType, types.CodeType, types.FrameType, TaxBenefitSystem, ParameterNode, Variable, Entity)


def buffer(array):
    while isinstance(array.base, np.ndarray):
        array = array.base
    return array


def reach(roots, stop=()):
    """Every array buffer reachable from ``roots`` through any reference,
    without passing through another simulation, a system or a class."""
    stop = {id(s) for s in stop}
    seen, found, wait = set(), {}, []
    for root in roots:
        seen.add(id(root))
        wait += [(k, v) for k, v in vars(root).items()]
    while wait:
        key, value = wait.pop()
        if isinstance(value, np.ndarray):
            b = buffer(value)
            found.setdefault(id(b), (key, b))
            continue
        if id(value) in seen or id(value) in stop or isinstance(value, PRUNE + (Core, str, bytes, int, float, bool, type(None))):
            continue
        seen.add(id(value))
        if isinstance(value, dict):
            wait += [(f"{key}/{str(k)[:40]}", v) for k, v in value.items()]
            wait += [(f"{key}/key", k) for k in value if not isinstance(k, (str, int))]
        else:
            wait += [(key, v) for v in gc.get_referents(value)]
    return found


def one(state="TX", **kwargs):
    return Simulation(situation=household(state, {"person": {"age": 40, "employment_income": 30_000}}), **kwargs)


def temp(sim, name="trial", wages=50_000.0):
    return pb.temporary_override_branch(sim, name, P, {WAGES: np.array([wages])})


def reform(changes):
    return Reform.from_dict(changes, country_id="us")


SD0 = {"gov.irs.deductions.standard.amount.SINGLE": {f"{YEAR}-01-01": 0}}
CASES = []


def case(f):
    CASES.append(f)
    return f


def agi(sim):
    return float(sim.calculate(AGI, YEAR)[0])


@case
def nested_same_name_same_simulation():
    s = one()
    with temp(s, wages=50_000) as a:
        assert agi(a) == 50_000
        with temp(s, wages=60_000) as b:
            assert b is not a and agi(b) == 60_000
            assert s.branches["trial"] is b
        assert s.branches["trial"] is a and held(a) and not held(b)
        assert agi(a) == 50_000 and float(a.calculate("income_tax", YEAR)[0]) > 0
    assert not held(a) and "trial" not in s.branches
    return "both released, each once"


@case
def nested_same_name_inside_the_branch():
    s = one()
    with temp(s) as a:
        agi(a)
        with temp(a, wages=70_000) as b:
            assert b is a
        assert held(a) and s.branches["trial"] is a
        assert agi(a) == 70_000
    assert not held(a)
    return "inner use neither removed nor emptied it"


@case
def descendant_with_an_ancestors_name():
    s = one()
    with temp(s) as a:
        with temp(a, "x", 55_000) as x:
            with temp(x, "trial", 56_000) as t:
                assert t is not a and agi(t) == 56_000
            assert not held(t) and held(x) and held(a) and agi(x) == 55_000
        assert agi(a) == 50_000
    return "only the descendant was emptied"


@case
def released_twice_under_one_name():
    s = one()
    with pb.released(s.temporary_branch("trial")) as a:
        agi(a)
        try:
            with pb.released(s.temporary_branch("trial")) as b:
                raise SystemError("not refused")
        except ValueError as e:
            assert "already" in str(e)
        assert s.branches["trial"] is a and held(a) and agi(a) == 30_000
    keep = s.get_branch("kept")
    keep.set_input(WAGES, YEAR, np.array([1_000.0]))
    try:
        with pb.released(s.temporary_branch("kept")):
            raise SystemError("not refused")
    except ValueError:
        pass
    assert agi(keep) == 1_000
    try:
        with pb.released(keep.temporary_branch("kept")):
            raise SystemError("not refused")
    except ValueError:
        pass
    assert agi(keep) == 1_000
    return "core refuses the second use; the first is intact"


@case
def held_branch_and_its_children_survive_a_raise():
    s = one()
    h = s.get_branch("trial")
    h.set_input(WAGES, YEAR, np.array([1_000.0]))
    c = h.get_branch("child")
    assert agi(c) == 1_000
    before = {k: v[1].tobytes() for k, v in reach([h, c]).items()}
    for error in (ZeroDivisionError, KeyboardInterrupt, GeneratorExit):
        try:
            with temp(s) as b:
                agi(b)
                raise error
        except BaseException as e:
            assert isinstance(e, error)
        assert not held(b) and s.branches["trial"] is h
    after = {k: v[1].tobytes() for k, v in reach([h, c]).items()}
    assert before == after and agi(h) == 1_000 and agi(c) == 1_000
    return f"{len(before)} arrays unchanged"


@case
def current_law_copy_built_inside_the_block():
    out = []
    for read_only in (False, True):
        s = one(reform=reform(SD0))
        if read_only:
            s.make_read_only()
        with temp(s) as b:
            copy_ = b.current_law_simulation()
            tax = float(copy_.calculate("income_tax", YEAR)[0])
            b.calculate("income_tax", YEAR)
            with temp(b, "deeper", 70_000) as d:
                assert d.current_law_simulation() is copy_
        assert s.current_law_simulation() is copy_ and held(copy_)
        assert float(copy_.calculate("income_tax", YEAR)[0]) == tax
        assert not held(b) and not held(d)
        out.append(tax)
    return out


@case
def branch_of_the_current_law_copy():
    s = one(reform=reform(SD0))
    base = s.baseline
    t0 = float(base.calculate("income_tax", YEAR)[0])
    with temp(base) as b:
        assert b.parent_branch is base
        b.calculate("income_tax", YEAR)
    assert not held(b) and held(base)
    assert float(s.baseline.calculate("income_tax", YEAR)[0]) == t0
    return t0


@case
def clone_of_a_reform_simulation_inside_the_branch():
    s = one(reform=reform(SD0))
    s.baseline.calculate("income_tax", YEAR)
    with temp(s) as b:
        k = b.clone()
        k.calculate("income_tax", YEAR)
    assert held(k) and agi(k) == 50_000 and held(s.baseline)
    return "the copy still works"


@case
def calculation_open_in_a_thread():
    s = one()
    go, inside = threading.Event(), threading.Event()
    real = Core._calculate
    result, late = {}, []

    @functools.wraps(real)
    def slow(self, name, *a, **k):
        if self.branch_name == "trial" and name == "income_tax" and threading.current_thread() is not threading.main_thread():
            inside.set()
            go.wait(60)
        return real(self, name, *a, **k)

    Core._calculate = slow
    try:
        with temp(s) as b:
            t = threading.Thread(target=lambda: result.update(tax=float(b.calculate("income_tax", YEAR)[0])))
            t.start()
            inside.wait(60)
        open_kept = bool(b._open_frames)
        go.set()
        t.join(120)
    finally:
        Core._calculate = real
    with temp(s) as b2:
        want = float(b2.calculate("income_tax", YEAR)[0])
    assert open_kept and result == {"tax": want}
    return f"kept while open; result {want}; still holds {len(held(b))} arrays afterwards"


@case
def long_term_care_values_in_a_temporary_branch():
    month = "2026-07"
    person = {
        "age": {"2026": 75}, "is_ssi_aged_blind_disabled": {"2026": True},
        "medicaid_ltss_setting": {month: "INSTITUTIONAL"}, "medicaid_ltss_waiver": {month: "NONE"},
        "medicaid_ltss_non_delaware_assistance_unit_size": {month: 1}, "medicaid_ltss_has_community_spouse": {month: True},
        "medicaid_ltss_individual_countable_resources": {month: 2_000},
        "medicaid_ltss_reported_gross_unearned_income": {month: 2_500},
        "medicaid_ltss_csra": {month: 72_529.37},
        "medicaid_ltss_non_delaware_community_spouse_countable_resources": {month: 72_529},
    }
    out = {}
    for state in ("WA", "TX", "MN"):
        s = Simulation(situation={"people": {"p": person}, "marital_units": {"m": {"members": ["p"]}}, "households": {"h": {"members": ["p"], "state_code": {"2026": state}}}})
        names = ("medicaid_ltss_csra", "medicaid_ltss_csra_resource_eligible", "medicaid_ltss_financial_pathway", "medicaid_ltss_gross_earned_income")
        first = [np.array(s.calculate(n, month)) for n in names]
        with pb.temporary_override_branch(s, "trial", P, {"medicaid_ltss_individual_countable_resources": (T["period"](month), np.array([1_500.0]))}) as b:
            inside = [np.array(b.calculate(n, month)) for n in names]
            size = len(held(b))
        left = {w: a.nbytes for k, (w, a) in reach([b]).items() if k not in reach([s])}
        again = [np.array(s.calculate(n, month)) for n in names]
        assert all(np.array_equal(x, y) for x, y in zip(first, again))
        out[state] = {"held before": size, "held after": len(held(b)), "left by any route": left}
    return out


@case
def made_read_only_inside_the_block():
    s = one()
    with temp(s) as b:
        agi(b)
        b.make_read_only()
        c = b.get_branch("c")
        agi(c)
    assert not held(b)
    try:
        b.calculate(AGI, YEAR)
        raise SystemError("calculated")
    except RuntimeError as e:
        assert "emptied" in str(e)
    return f"unregistered child of a read-only branch still holds {len(held(c))} arrays"


@case
def every_way_to_use_an_emptied_branch():
    s = one()
    s.calculate("household_net_income", YEAR)
    with temp(s) as b:
        person, unit, hh = b.person, b.tax_unit, b.household
        holder = person.get_holder("age")
        b.calculate("household_net_income", YEAR)
    uses = {
        "calculate": lambda: b.calculate(AGI, YEAR),
        "calc": lambda: b.calc(AGI, YEAR),
        "df": lambda: b.df([AGI], YEAR),
        "calculate_add": lambda: b.calculate_add(AGI, YEAR),
        "calculate_divide": lambda: b.calculate_divide(AGI, "2026-01"),
        "calculate_output": lambda: b.calculate_output(AGI, YEAR),
        "calculate_dataframe": lambda: b.calculate_dataframe([AGI], YEAR),
        "_calculate": lambda: b._calculate(AGI, P),
        "Core.calculate": lambda: Core.calculate(b, AGI, YEAR),
        "person()": lambda: person("age", YEAR),
        "unit.sum": lambda: unit.sum(unit.members("age", YEAR)),
        "unit.members()": lambda: unit.members("age", YEAR),
        "person.tax_unit()": lambda: person.tax_unit(AGI, YEAR),
        "person.household()": lambda: person.household("household_net_income", YEAR),
        "get_array": lambda: b.get_array("age", YEAR),
        "get_holder": lambda: b.get_holder("age"),
        "population.get_holder.get_array": lambda: person.get_holder("age").get_array(P),
        "kept holder.get_array": lambda: holder.get_array(P, "trial"),
        "person.has_any_input": lambda: person.has_any_input("age"),
        "set_input": lambda: b.set_input("age", YEAR, np.array([1])),
        "get_branch": lambda: b.get_branch("z"),
        "clone": lambda: b.clone(),
        "temporary_branch": lambda: b.temporary_branch("z").__enter__(),
        "derivative": lambda: b.derivative(AGI, WAGES, P),
        "to_input_dataframe": lambda: b.to_input_dataframe(),
        "get_known_periods": lambda: b.get_known_periods("age"),
        "current_law_simulation": lambda: b.current_law_simulation(),
        "drop_computed_arrays": lambda: b.drop_computed_arrays(),
        "get_memory_usage": lambda: b.get_memory_usage(),
        "describe_entities": lambda: b.describe_entities(),
        "input_variables": lambda: b.get_input_variables(),
    }
    seen = {}
    for name, use in uses.items():
        try:
            seen[name] = f"returned {str(use())[:60]!r}"
        except BaseException as e:
            seen[name] = type(e).__name__
    for name, what in seen.items():
        print("     use", name, "->", what)
    return "listed above"


@case
def other_simulation_wide_tools_after_a_release():
    situation = FORMULAS["Medicaid adult group"][0]
    want = Simulation(situation=situation).calculate("household_net_income", YEAR)
    out = {}
    s = Simulation(situation=situation, trace=True)
    out["trace"] = np.array_equal(s.calculate("household_net_income", YEAR), want)
    out["log lines"] = len(s.tracer.computation_log.lines()) if hasattr(s.tracer, "computation_log") else None
    s = Simulation(situation=situation)
    with s.count_calculations() as counts:
        out["counted"] = np.array_equal(s.calculate("household_net_income", YEAR), want)
    out["count rows"] = len(counts.to_dict()["formulas"])
    s = Simulation(situation=situation, trace=True)
    with s.record_dependencies() as r:
        out["recorded, traced"] = np.array_equal(s.calculate("household_net_income", YEAR), want)
    out["keys"] = len(r.record().keys)
    twin = copy.deepcopy(s)
    out["deepcopy"] = np.array_equal(twin.calculate("household_net_income", YEAR), want)
    s2 = Simulation(situation=situation)
    s2.calculate("household_net_income", YEAR)
    k = s2.clone()
    out["clone"] = np.array_equal(k.calculate("household_net_income", YEAR), want)
    s2.set_input(WAGES, YEAR, np.array([9_000.0, 4_000.0, 0.0]) + 500)
    out["after set_input"] = float(s2.calculate("household_net_income", YEAR)[0] - want[0])
    s3 = Simulation(situation=situation)
    s3.set_input(WAGES, YEAR, np.array([9_000.0, 4_000.0, 0.0]) + 500)
    out["fresh"] = float(s3.calculate("household_net_income", YEAR)[0] - want[0])
    assert out["after set_input"] == out["fresh"] and all(v is not False for v in out.values()), out
    return out


@case
def results_that_share_storage_with_an_emptied_branch():
    """Which stored arrays of the live simulation are an emptied branch's own?"""
    real = pb.release_branch
    for name, (situation, variable, when, _, changes) in FORMULAS.items():
        s = Simulation(situation=situation, reform=reform(changes) if changes else None)
        gone = {}

        def noting(branch):
            live = reach(everyone(s, [branch]))
            for key, value in reach(family(branch)).items():
                if key not in live:
                    gone[key] = value
            real(branch)

        pb.release_branch = noting
        try:
            result = s.calculate(variable, when)
        finally:
            pb.release_branch = real
        shared = {}
        for key, (where, b) in reach(everyone(s, [])).items():
            if key in gone:
                shared[where[-70:]] = gone[key][0][-60:]
        own = id(buffer(np.asarray(result))) in gone
        writable = [w for k, (w, b) in reach([s]).items() if k in gone and b.flags.writeable]
        print("     ", name, "| result is a branch's array:", own, "| stored in live simulations:", len(shared), sorted({w.split("/")[-3] if w.count("/") > 2 else w for w in shared})[:12])
    return "listed above"


@case
def nothing_left_by_any_route():
    """Follow every reference from each emptied branch, not only the known ones."""
    real = pb.release_branch
    for read_only in (False, True):
        for name, (situation, variable, when, _, changes) in FORMULAS.items():
            s = Simulation(situation=situation, reform=reform(changes) if changes else None)
            if read_only:
                s.make_read_only()
            gone = []

            def noting(branch):
                members = family(branch)
                real(branch)
                gone.extend(members)

            pb.release_branch = noting
            seen = {}
            calculate = Core._calculate

            @functools.wraps(calculate)
            def checking(self, *a, **k):
                result = calculate(self, *a, **k)
                if self is s and s._calculations_in_flight == 1:
                    live = reach(everyone(s, []))
                    for g in gone:
                        for key, (where, b) in reach([g]).items():
                            if key not in live:
                                seen[f"{g.branch_name}: {where}"] = b.nbytes
                return result

            Core._calculate = checking
            try:
                s.calculate(variable, when)
            finally:
                Core._calculate = calculate
                pb.release_branch = real
            print("     ", name, "read-only" if read_only else "plain", "| emptied", len(gone), "| arrays only they reach:", dict(list(seen.items())[:6]) or 0, flush=True)
    return "listed above"


def family(branch):
    out = [branch]
    for m in out:
        out += [c for c in m.branches.values() if c.parent_branch is m]
    return out


def everyone(sim, without):
    out, wait = [], [sim]
    while wait:
        s = wait.pop()
        if any(s is o for o in out) or any(s is o for o in without):
            continue
        out.append(s)
        wait += list(s.branches.values())
        if s._current_law_source().simulation is not None:
            wait.append(s._current_law_source().simulation)
    return out


bad = 0
for f in CASES:
    try:
        print("OK ", f.__name__, "|", f(), flush=True)
    except BaseException:
        bad += 1
        print("BAD", f.__name__, "\n", traceback.format_exc()[-1800:], flush=True)
print("CASES", len(CASES), "BAD", bad)
