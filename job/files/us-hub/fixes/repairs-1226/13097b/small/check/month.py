"""Repeats the case of a child who turns 18 in July: month by month, alone, in its file and in the folder of new cases."""
import os
import pathlib
import subprocess
import sys

NAME = sys.argv[1]
F = pathlib.Path(os.environ["PROBEDIR"])
from policyengine_us import Simulation  # noqa: E402

Y = 2026


def situation():
    ages = {f"{Y}-{m:02d}": 17 if m < 7 else 18 for m in range(1, 13)}
    return dict(people=dict(parent=dict(age={Y: 45}, person_id={Y: 1}),
                            child=dict(age={Y: 17}, person_id={Y: 2}, parent_1_id={Y: 1}, meets_ssi_disability_criteria={Y: True}, child_support_received={Y: 3_600}, monthly_age=ages)),
                tax_units=dict(t=dict(members=["parent", "child"])), marital_units=dict(a=dict(members=["parent"]), b=dict(members=["child"])),
                households=dict(h=dict(members=["parent", "child"])))


for order in (["ssi", "ssi_child_support_exclusion"], ["ssi_child_support_exclusion", "ssi"], ["age_in_month", "ssi"]):
    sim = Simulation(situation=situation())
    print(NAME, "year", {v: round(float(sim.calculate(v, Y)[1]), 2) for v in order}, flush=True)
    for v in ("age_in_month", "is_child", "ssi_child_support_exclusion", "ssi"):
        print(NAME, "   ", v, [round(float(sim.calculate(v, f"{Y}-{m:02d}")[1]), 2) for m in range(1, 13)] if v != "is_child" else float(sim.calculate(v, Y)[1]), flush=True)
tree = os.getcwd()
core = next(p for p in sys.path if "/runtime/core-" in p)
code = """import os, sys
sys.path[:0] = [%r, %r]
os.chdir(%r)
import policyengine_us
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [%r], {'verbose': False}))"""
for what in ("one", "new/ssa__ssi__eligibility__income__ssi_child_support_exclusion.yaml", "new"):
    for again in range(3):
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code % (core, tree, tree, str(F / what))], capture_output=True, text=True)
        lines = (done.stdout + done.stderr).splitlines()
        print(NAME, what, "try", again + 1, "rc", done.returncode, [l.split(".yaml")[-1].strip() for l in lines if "exclusion.yaml " in l or "turns18.yaml " in l], [l.strip()[:150] for l in lines if "9168" in l and "differs" in l], flush=True)
