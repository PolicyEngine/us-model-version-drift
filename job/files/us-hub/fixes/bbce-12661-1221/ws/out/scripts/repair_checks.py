"""Check the two North Dakota cases and the households named in the issue texts.

With no argument this only starts the other steps, one after another:
- "plain": the whole screen test file, the comment check, and made-up
  households in Hawaii and North Dakota;
- one step per planted break: the North Dakota cases of the screen test file
  with that break, through the memory- and time-capped runner.
The breaks are made in memory. repo/ is not changed. A step that the runner
stops for time gives no result and is tried once more.
"""

import subprocess
import sys
import time

HERE = "/w/us-hub/fixes/bbce-12661-1221/ws/out/scripts/repair_checks.py"
CAPPED = ["/usr/bin/python3", "-I", "/w/uk-hub/tools/run_capped.py"]
GATE = "            & ~all_members_receive_ssi\n"
PASSES = "        passes = where(unrounded, within_maximum, allotment > 0)\n"
BREAKS = {
    "TANF cash or SSI passes above the maximum": (
        PASSES,
        "        passes = where(unrounded, within_maximum | cash_or_ssi_eligible, allotment > 0)\n",
    ),
    "reported TANF receipt overrides SSI for all": (
        GATE,
        '            & ~(all_members_receive_ssi & ~spm_unit("receives_tanf", period))\n',
    ),
    "a TANF amount overrides SSI for all": (
        GATE,
        '            & ~(all_members_receive_ssi & ~(add(spm_unit, period, ["tanf"]) > 0))\n',
    ),
}


def start_steps():
    code = (
        "import sys,runpy; sys.path[:0]={!r}; sys.argv={!r}; "
        "runpy.run_path(sys.argv[0], run_name='__main__')"
    )
    for name in ["plain", *BREAKS]:
        limits = ["--rss-gb", "6", "--timeout", "900"] if name == "plain" else ["--rss-gb", "4", "--timeout", "60"]
        for attempt in (1, 2):
            command = [*CAPPED, *limits, "--", sys.executable, "-I", "-B", "-c", code.format(sys.path[:2], [HERE, name])]
            print(f"===== {name} (try {attempt})", flush=True)
            began = time.time()
            done = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            print(done.stdout[-6000:], f"exit {done.returncode} after {time.time() - began:.0f} s", flush=True)
            if "run_capped: killed" not in done.stdout:
                break


def households(system):
    import numpy as np

    from policyengine_us import Simulation

    out = [
        "snap_unit_size",
        "snap_gross_income",
        "snap_net_income",
        "is_tanf_non_cash_eligible",
        "meets_snap_categorical_eligibility",
        "snap_allotment_before_eligibility",
        "snap_meets_state_allotment_requirement",
        "is_snap_eligible",
        "snap_normal_allotment",
    ]
    rows = [
        ("Hawaii, three SSI recipients", dict(state="HI", month="2026-05", earned=2000, ssi=36)),
        ("Hawaii, three SSI recipients and an ineligible student", dict(state="HI", month="2026-05", earned=2000, ssi=36, student=True)),
        ("Hawaii, TANF cash in the unit", dict(state="HI", month="2026-05", earned=2036, tanf=True)),
        ("Hawaii, neither TANF nor SSI", dict(state="HI", month="2026-05", earned=2036)),
        ("North Dakota, three SSI recipients, $5,805 gross", dict(state="ND", month="2024-11", earned=1900, ssi=35, medical=2061)),
        ("North Dakota, three SSI recipients, above the BBCE limit, zero allotment", dict(state="ND", month="2024-11", earned=3000, ssi=35)),
        ("North Dakota, TANF cash in the unit, $2,764 gross", dict(state="ND", month="2024-11", unearned=2764, tanf=True)),
        ("North Dakota, three report SSI, TANF cash in the unit, $2,764 gross", dict(state="ND", month="2024-11", unearned=2764, tanf=True, reports_ssi=True)),
    ]
    for label, r in rows:
        month, year = r["month"], r["month"][:4]
        people, names = {}, ["a", "b", "c"] + (["student"] if r.get("student") else [])
        for n in names:
            student = n == "student"
            people[n] = {
                "age": {year: 20 if student else 40},
                "employment_income": {year: 0 if student else 12 * r.get("earned", 0)},
                "alimony_income": {year: 12 * r.get("unearned", 0) if n == "a" else 0},
                "ssi": {month: 0 if student else r.get("ssi", 0)},
                "receives_ssi": {month: not student and r.get("reports_ssi", False)},
                "is_snap_ineligible_student": {month: student},
                "meets_snap_work_requirements_person": {month: True},
                "meets_snap_general_work_requirements": {month: True},
            }
        unit = {"members": names, "tanf": {year: 0}, "receives_tanf": {month: r.get("tanf", False)}}
        if "medical" in r:
            unit["snap_excess_medical_expense_deduction"] = {month: r["medical"]}
        group = {"g": {"members": names}}
        sim = Simulation(
            tax_benefit_system=system,
            situation=dict(
                people=people,
                spm_units={"g": unit},
                tax_units=group,
                families=group,
                marital_units={n: {"members": [n]} for n in names},
                households={"g": {"members": names, "state_code": {year: r["state"]}}},
            ),
        )
        print(label, "|", month, "|", {v: np.asarray(sim.calculate(v, month))[0].item() for v in out}, flush=True)


def one_step(name):
    import contextlib
    import gc
    import io
    import os
    import re
    import runpy

    began = time.time()
    gc.disable()
    import policyengine_us
    from policyengine_core.tools import test_runner
    from policyengine_us.system import system

    gc.collect()
    gc.freeze()
    gc.enable()
    root = os.path.dirname(policyengine_us.__file__)
    print("model", root, f"loaded in {time.time() - began:.0f} s", flush=True)
    path = "gov/usda/snap/eligibility/snap_meets_state_allotment_requirement"
    options = {"verbose": False}
    if name != "plain":
        source = open(os.path.join(root, "variables", path + ".py")).read()
        old, new = BREAKS[name]
        assert source.count(old) == 1, name
        space = {}
        exec(compile(source.replace(old, new), "variant", "exec"), space)
        system.replace_variable(space["snap_meets_state_allotment_requirement"])
        options["name_filter"] = "North Dakota"
    text = io.StringIO()
    with contextlib.redirect_stdout(text), contextlib.redirect_stderr(text):
        test_runner.run_tests(system, [os.path.join(root, "tests/policy/baseline", path + ".yaml")], options)
    text = text.getvalue()
    count = re.findall(r"=+ (.*(?:passed|failed).*?) in ", text)
    print("screen cases:", count[-1] if count else text[-1500:])
    for case in dict.fromkeys(re.findall(r"Test '([^\n]*?)':", text)):
        print("    fails:", case)
    print(f"{time.time() - began:.0f} s so far", flush=True)
    if name == "plain":
        checks = runpy.run_path(os.path.join(root, "tests/code_health/test_source_conflicts.py"))
        checks["test_conflict_sounding_comments_do_not_grow"]()
        print("comment check passed", flush=True)
        households(system)


if __name__ == "__main__":
    one_step(sys.argv[1]) if len(sys.argv) > 1 else start_steps()
