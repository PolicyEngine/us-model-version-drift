"""The existing rate test with line 16 from the parts only, and with the flag held in its fresh simulations."""
import importlib.util
import os
import sys
import tempfile

import numpy as np
import policyengine_us
import pytest

ROOT = os.path.dirname(policyengine_us.__file__)
PATH = os.path.join(ROOT, "tests/core/test_capital_gains_mtr_measurement.py")
import policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines as lines

spec = importlib.util.spec_from_file_location("rate_tests", PATH)
tests = importlib.util.module_from_spec(spec)
sys.modules["rate_tests"] = tests
spec.loader.exec_module(tests)


def run(path, label):
    code = pytest.main(
        ["-q", "-p", "no:cacheprovider", f"--rootdir={os.path.dirname(ROOT)}", path, "-k", "branch_rate_matches", "--tb=line"]
    )
    print(f"[{label}] pytest exit {int(code)}", flush=True)


def show(label):
    base = tests.simulate([("TX", [(250_000, 0, -10_000)])])
    print(f"[{label}] $250,000 of wages, $10,000 loss as a total: rate {tests.measured_rate(base)}", flush=True)


original = lines.person_schedule_d_gains


def parts_only(person, period):
    return person("short_term_capital_gains", period).astype(float) + person(
        "long_term_capital_gains", period
    )


lines.person_schedule_d_gains = parts_only
show("line 16 from parts only")
run(PATH, "existing test, line 16 from parts only")
lines.person_schedule_d_gains = original
show("change")

text = open(PATH).read()
old = "        higher = simulate(higher_households)\n"
assert text.count(old) == 1
new = old + (
    '        higher.set_input(\n            "uses_entered_capital_gains",\n            YEAR,\n'
    '            base.calculate("uses_entered_capital_gains", YEAR),\n        )\n'
)
folder = tempfile.mkdtemp()
held = os.path.join(folder, "test_held_flag.py")
open(held, "w").write(text.replace(old, new))
run(held, "test with the flag held")

spec = importlib.util.spec_from_file_location("held_tests", held)
fixed = importlib.util.module_from_spec(spec)
sys.modules["held_tests"] = fixed
spec.loader.exec_module(fixed)
base, fresh = fixed.fresh_simulation_rate([("TX", [(40_000, 0, -10_000)]), ("TX", [(250_000, 50_000)])])
print("[test with the flag held] two Texans: measured", fixed.measured_rate(base), "fresh", fresh, flush=True)
