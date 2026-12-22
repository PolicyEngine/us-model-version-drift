"""Work through a list of checks in runs of a few minutes each.

Each finished check is one line in out/queue/<tree>.jsonl, so the next run
starts where the last one stopped. TREE is the folder that holds
policyengine_us. A run begins no check in the last 80 s of its time limit.
A check named "test" is a pytest file, "yaml" a YAML file or folder, "break" a
line of the release code broken in memory, "values" a household calculated and
saved, and "formula" one row of the FORMULAS table calculated and saved.
"""

import gc
import json
import os
import re
import resource
import runpy
import subprocess
import sys
import time

START = time.time()
W = "/w/us-hub/fixes/branch-release-1221/ws"
TREE = os.environ["TREE"]
NAME = os.path.basename(TREE)


def seconds_to_start():
    """The time limit this run was given (its parent's --timeout), less a margin."""
    parent = subprocess.run(
        ["/bin/ps", "-o", "command=", "-p", str(os.getppid())],
        capture_output=True,
        text=True,
    ).stdout
    limit = re.search(r"--timeout (\d+)", parent)
    return (int(limit.group(1)) if limit else 300) - 80


SECONDS = seconds_to_start()
ORDER = ["values", "formula", "measure", "break", "yaml", "test"]
KINDS = [k for k in ORDER if k in os.environ.get("KINDS", ",".join(ORDER)).split(",")]
sys.path[:] = [TREE, f"{W}/out/scripts"] + [
    p for p in sys.path if p != f"{W}/repo" or TREE.endswith("repo")
]

import numpy as np
import policyengine_core.simulations.simulation as core
import policyengine_us
import policyengine_us.tools.period_branch as module
import pytest
from policyengine_core.reforms import Reform
from policyengine_core.tools.test_runner import OpenFiscaPlugin
from policyengine_us import CountryTaxBenefitSystem, Simulation
from situations import CASES, VARIABLES, YEAR

assert policyengine_us.__file__.startswith(TREE + "/"), policyengine_us.__file__
gc.collect()
gc.freeze()

NEW_TESTS = f"{W}/repo/policyengine_us/tests/core/test_released_temporary_branches.py"
TESTS = [
    "core/test_tob_branch_lifecycle.py",
    "core/test_marginal_rate_branches.py",
    "core/test_marginal_tax_rate_coverage.py",
    "core/test_employer_payroll_tax_incidence.py",
    "core/test_behavioral_response_measurements.py",
    "core/test_behavioral_response_measurement_copies.py",
    "test_ny_itemizes_property.py",
]
YAML = [
    "gov/hhs/medicaid/eligibility/categories/adult/meets_medicaid_adult_group_child_coverage_requirement.yaml",
    "gov/states/co/ssa/oap/co_oap_deeming_exempt.yaml",
    "gov/states/co/ssa/state_supplement",
    "gov/states/il/hfs/smib",
    "gov/states/mo/dss/tanf/non_parent_caretaker",
    "gov/states/ny/tax/income/taxable_income/deductions/itemized/ny_itemizes.yaml",
    "gov/states/ny/tax/income/taxable_income/deductions/ny_deductions.yaml",
    "gov/states/ny/tax/income/credits/ny_college_tuition_credit_eligible.yaml",
    "gov/hhs/medicaid/income/deemed/from_ineligible_parent/medicaid_parental_deeming_child_rules.yaml",
    "gov/hhs/medicaid/eligibility/categories/medically_needy/medicaid_parental_medical_expense_share.yaml",
    "gov/hhs/medicaid/eligibility/categories/medically_needy/is_medically_needy_for_medicaid.yaml",
    "gov/states/va/tax/income/credits/va_claims_eitc_or_low_income_credit.yaml",
    "gov/states/va/tax/income/subtractions/va_federal_state_employees_subtraction.yaml",
    "gov/states/va/tax/income/subtractions/va_national_guard_subtraction.yaml",
    "household/marginal_tax_rate.yaml",
    "household/marginal_tax_rate_including_health_benefits.yaml",
    "household/cliff_evaluated.yaml",
]


class Results:
    def __init__(self):
        self.failed, self.passed = [], 0

    def pytest_runtest_logreport(self, report):
        if report.failed:
            self.failed.append(report.nodeid.split("::")[-1])
        elif report.when == "call" and report.passed:
            self.passed += 1


def run_pytest(path, *arguments, plugins=()):
    results = Results()
    status = pytest.main(
        [path, "-q", "--no-header", "-p", "no:cacheprovider", "--tb=short", *arguments],
        plugins=[results, *plugins],
    )
    return {"status": int(status), "passed": results.passed, "failed": results.failed}


def stored_arrays(simulation, case, saved):
    for population in simulation.populations.values():
        for name, holder in population._holders.items():
            for key, array in holder._memory_storage._arrays.items():
                array = np.asarray(array)
                if array.dtype.kind == "O":
                    array = array.astype(str)
                saved[f"stored|{case}|{name}|{key}"] = array.copy()


def save(kind, case, saved):
    folder = f"{W}/out/{kind}/{NAME}"
    os.makedirs(folder, exist_ok=True)
    np.savez(f"{folder}/{case.replace(' ', '_')}.npz", **saved)
    return {"arrays": len(saved)}


def values(case):
    simulation, saved = Simulation(situation=CASES[case]), {}
    for variable in VARIABLES:
        saved[f"asked|{case}|{variable}"] = np.asarray(
            simulation.calculate(variable, YEAR)
        ).copy()
    stored_arrays(simulation, case, saved)
    return save("values", case, saved)


# The original tree has no such helpers; the table does not use them.
if NAME != "repo":
    for helper in ("release_branch", "released", "temporary_override_branch"):
        assert not hasattr(module, helper)
        setattr(module, helper, None)
table = {"__name__": "table"}
exec(compile(open(NEW_TESTS).read(), NEW_TESTS, "exec"), table)


def formula(name):
    situation, variable, when, _, changes = table["FORMULAS"][name]
    saved = {}
    for read_only in (False, True):
        reform = Reform.from_dict(changes, country_id="us") if changes else None
        simulation = Simulation(situation=situation, reform=reform)
        if read_only:
            simulation.make_read_only()
        case = f"{name}{' read-only' if read_only else ''}"
        saved[f"asked|{case}|{variable}"] = np.asarray(
            simulation.calculate(variable, when)
        ).copy()
        stored_arrays(simulation, case, saved)
    return save("formulas", name, saved)


FUNCTIONS = ["release_branch", "released", "open_temporarily", "temporary_override_branch"]
SOURCE = open(module.__file__).read()


def code_of(function):
    return getattr(function, "__wrapped__", function)


def broken(label):
    old, new, select = BREAKS[label]
    if old:
        assert SOURCE.count(old) == 1, (label, SOURCE.count(old))
    space = {"__name__": module.__name__}
    text = SOURCE.replace(old, new) if old else SOURCE
    exec(compile(text, module.__file__, "exec"), space)
    kept = {name: code_of(getattr(module, name)).__code__ for name in FUNCTIONS}
    kept_names = module._HELD_OUTSIDE_POPULATIONS
    for name in FUNCTIONS:
        code_of(getattr(module, name)).__code__ = code_of(space[name]).__code__
    module._HELD_OUTSIDE_POPULATIONS = space["_HELD_OUTSIDE_POPULATIONS"]
    try:
        return run_pytest(NEW_TESTS, "-k", select, "--tb=no")
    finally:
        for name in FUNCTIONS:
            code_of(getattr(module, name)).__code__ = kept[name]
        module._HELD_OUTSIDE_POPULATIONS = kept_names


if NAME == "repo":
    KINDS.insert(0, "compare")
if "break" in KINDS:
    from breaks_table import BREAKS

system = []


def yaml(path):
    if not system:
        system.append(CountryTaxBenefitSystem())
    path = f"{TREE}/policyengine_us/tests/policy/baseline/{path}"
    return run_pytest(path, plugins=[OpenFiscaPlugin(system[0], {"verbose": False})])


def one_test(item):
    """The tests of a file that no earlier run finished.

    Microsimulation cases build a small dataset in memory; they are left to CI.
    """
    path = item.removesuffix(" (rest)")
    finished = [i.split("::")[1] for k, i in done if i.startswith(f"{path}::")]
    skip = " or ".join(["microsimulation", *finished])
    return run_pytest(f"{TREE}/policyengine_us/tests/{path}", "-k", f"not ({skip})")


def measure(variable):
    """What each branch holds at the end of the calculation; see measure.py."""
    leave = core._Frame.__exit__
    os.environ.update(MODE="wall", VARIABLE=variable)
    try:
        runpy.run_path(f"{W}/out/scripts/measure.py")
    finally:
        core._Frame.__exit__ = leave
    return {}


def compare(kind):
    """Compare what the two trees saved; see compare.py."""
    os.environ.update(A=f"{W}/out/{kind}/orig", B=f"{W}/out/{kind}/repo")
    result = runpy.run_path(f"{W}/out/scripts/compare.py")
    return {
        "arrays": len(result["left"] & result["right"]),
        "values": result["values"],
        "different": len(result["different"]),
        "keys_in_one_only": len(result["left"] ^ result["right"]),
        "nonzero": {k: v for k, v in result["nonzero"].items()},
    }


RUN = {
    "compare": compare,
    "measure": measure,
    "test": one_test,
    "values": values,
    "formula": formula,
    "break": broken,
    "yaml": yaml,
}
WORK = {
    "compare": ["values", "formulas"],
    "measure": ["household_net_income", "marginal_tax_rate"],
    # ITEMS names test files or functions; it replaces the standard list.
    "test": os.environ["ITEMS"].split()
    if "ITEMS" in os.environ
    else [f"{path} (rest)" for path in TESTS[1:]],
    "values": list(CASES),
    "formula": list(table["FORMULAS"]),
    "break": list(BREAKS) if "break" in KINDS else [],
    "yaml": YAML,
}
os.makedirs(f"{W}/out/queue", exist_ok=True)
record = f"{W}/out/queue/{NAME}.jsonl"
done = set()
if os.path.exists(record):
    done = {(r["kind"], r["item"]) for r in map(json.loads, open(record))}
left = [(k, i) for k in KINDS for i in WORK[k] if (k, i) not in done]
print(f"{NAME}: {len(done)} done, {len(left)} left, ready after {time.time() - START:.0f} s, may start checks for {SECONDS} s", flush=True)
for kind, item in left:
    # Stop well before the 6 GB cap: the next run starts with a new process.
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e9
    if time.time() - START > SECONDS or peak > 3.5:
        print(f"stopping after {time.time() - START:.0f} s at {peak:.1f} GB peak")
        break
    began = time.time()
    result = {"kind": kind, "item": item, **RUN[kind](item)}
    result["seconds"] = round(time.time() - began, 1)
    with open(record, "a") as f:
        f.write(json.dumps(result) + "\n")
    print("DONE", json.dumps(result)[:400], flush=True)
    done.add((kind, item))
    gc.collect()
print(f"LEFT {len([one for one in left if one not in done])}", flush=True)
