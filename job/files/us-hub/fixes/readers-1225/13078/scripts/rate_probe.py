"""Compare the capital gains rate measured in a branch with fresh simulations, for households with and without a total."""
import importlib.util
import os
import sys

import numpy as np
import policyengine_us

ROOT = os.path.dirname(policyengine_us.__file__)
PATH = os.path.join(ROOT, "tests/core/test_capital_gains_mtr_measurement.py")
spec = importlib.util.spec_from_file_location("rate_tests", PATH)
tests = importlib.util.module_from_spec(spec)
sys.modules["rate_tests"] = tests
spec.loader.exec_module(tests)

import policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines as lines

CASES = {
    "two Texans of the new test": [
        ("TX", [(40_000, 0, -10_000)]),
        ("TX", [(250_000, 50_000)]),
    ],
    "both with a total": [
        ("TX", [(0, 300_000, 300_000)]),
        ("TX", [(0, 0, 300_000)]),
    ],
    "total beside parts, gains only": [
        ("TX", [(0, 0, 300_000)]),
        ("TX", [(0, 300_000)]),
    ],
}


def compare(label):
    for name, households in CASES.items():
        base, fresh = tests.fresh_simulation_rate(households)
        measured = tests.measured_rate(base)
        nii = base.calculate("net_investment_income", "2026")
        print(f"[{label}] {name}: measured {np.round(measured, 4)} fresh {np.round(fresh, 4)} nii {nii}", flush=True)


compare("change")

original = lines.person_schedule_d_gains


def parts_only(person, period):
    return person("short_term_capital_gains", period).astype(float) + person(
        "long_term_capital_gains", period
    )


lines.person_schedule_d_gains = parts_only
compare("line 16 from parts only")
lines.person_schedule_d_gains = original

# A total equal to the long-term gain, with a behavioral response to a higher rate.
reform = {
    "gov.irs.capital_gains.rates.2": {"2026-01-01.2026-12-31": 0.2},
    "gov.simulation.capital_gains_responses.semi_elasticity": {"2026-01-01.2026-12-31": 3.0},
}
for label, gains in (("parts only", (0, 300_000)), ("parts and equal total", (0, 300_000, 300_000))):
    try:
        sim = tests.simulate([("TX", [gains])], reform=reform)
        row = {
            name: float(sim.calculate(name, "2026")[0])
            for name in (
                "long_term_capital_gains",
                "capital_gains",
                "uses_entered_capital_gains",
                "adjusted_gross_income",
                "net_investment_income",
                "net_investment_income_tax",
            )
        }
        print(f"[response] {label}: {row}", flush=True)
    except Exception as error:  # report and go on
        print(f"[response] {label}: {type(error).__name__}: {error}", flush=True)

import pytest

code = pytest.main(
    [
        "-q",
        "-s",
        "-p",
        "no:cacheprovider",
        f"--rootdir={os.path.dirname(ROOT)}",
        PATH,
        "-k",
        "branch_rate_matches or set_after_construction",
        "--hypothesis-verbosity=verbose",
    ]
)
print("pytest exit", code)
