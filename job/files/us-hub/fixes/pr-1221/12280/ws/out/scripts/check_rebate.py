"""Tests for the New Mexico senior property tax rebate change, in one run.

1. The New Mexico tax YAML folder and every other YAML file that reads the rebate.
2. The Python tests that name the changed variables, plus the repository checks.
3. A comparison on made-up households: joint return against separate returns, the
   printed worksheet against the model, and main's formulas against the new ones.
4. The YAML cases again with one rule broken at a time, to see that they fail.
"""

import importlib.util
import json
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent
REPO = OUT.parent / "repo"
BASE = REPO / "policyengine_us/tests/policy/baseline"
NM = BASE / "gov/states/nm/tax/income"
REBATE = [
    str(NM / "rebates/nm_property_tax_rebate.yaml"),
    str(NM / "rebates/nm_property_tax_rebate_eligibility.yaml"),
]
YAML = [
    [str(NM)],
    [
        str(BASE / "gov/states/tax/property"),
        str(BASE / "gov/states/tax/income/state_income_tax_rebate_adjustment.yaml"),
        str(BASE / "gov/states/tax/income/state_itemized_deductions.yaml"),
        str(BASE / "gov/states/tax/income/taxsim_state_eitc.yaml"),
        str(BASE / "gov/irs/salt_refund_integration.yaml"),
        str(BASE / "gov/states/household"),
    ],
]
PYTEST = [
    "policyengine_us/tests/core/test_claimable_filer_nm_invariants.py",
    "policyengine_us/tests/core/test_claimable_filer_federal_invariants.py",
    "policyengine_us/tests/core/test_age_in_month.py",
    "policyengine_us/tests/test_household_spm_resource_parity.py",
    "policyengine_us/tests/test_aggregate_list_integrity.py",
    "policyengine_us/tests/test_parameter_files.py",
    "policyengine_us/tests/policy/baseline/gov/tax/income/test_legacy_state_umbrellas.py",
    "policyengine_us/tests/code_health",
]


def child(mode, *args):
    code = (
        "import sys,runpy; sys.path[:0]=%r; sys.argv=%r; runpy.run_path(%r, run_name='__main__')"
        % (sys.path[:2], [__file__, mode, *args], __file__)
    )
    done = subprocess.run(
        [sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True
    )
    return done.returncode, done.stdout + done.stderr


def run_yaml(paths, system=None):
    from policyengine_core.tools.test_runner import run_tests

    from policyengine_us import CountryTaxBenefitSystem

    return run_tests(system or CountryTaxBenefitSystem(), paths, {"verbose": False})


def run_pytest(path):
    import pytest

    import policyengine_us  # noqa: F401

    return pytest.main(
        ["-q", "-p", "no:cacheprovider", f"--rootdir={REPO}", str(REPO / path)]
    )


def broken(name):
    """Run the rebate YAML files with one rule broken."""
    import policyengine_us  # noqa: F401
    from policyengine_us.variables.gov.states.nm.tax.income import (
        _separate_returns as module,
    )

    joint = module.joint_return_amount
    if name == "each spouse uses only their own amounts":
        module.joint_return_amount = lambda unit, period, amount: amount
    if name == "a spouse under 65 is left out of the couple's amounts":
        module.joint_return_amount = lambda unit, period, amount: joint(
            unit, period, amount * (unit("age_head", period) >= 65)
        )
    from policyengine_us import CountryTaxBenefitSystem

    system = CountryTaxBenefitSystem()
    if name == "separate filers get the whole rebate":
        share = system.parameters.gov.states.nm.tax.income.rebates.property_tax
        share.separate_filer_share.update(
            start=__import__("policyengine_core.periods").periods.instant("2021-01-01"),
            value=1,
        )
    return run_yaml(REBATE, system)


TABLE = [20, 25, 30, 35, 40, 45, 50, 55, 60, 75, 90, 105, 120, 135, 150, 180]


def worksheet(tax, rent, income, separate):
    """2025 PIT-RC lines 15 to 17c, written out from the instructions."""
    import math

    if income > 16_000:
        return 0
    line_17b = TABLE[max(0, math.ceil(income / 1_000) - 1)]
    line_17c = max(0, tax + 0.06 * rent - line_17b)
    return min(line_17c / 2, 125) if separate else min(line_17c, 250)


def compare():
    import numpy as np
    from policyengine_core.reforms import Reform

    from policyengine_us import Simulation

    rng = np.random.default_rng(12280)

    def pick(options):
        return options[int(rng.integers(len(options)))]

    def load(name):
        spec = importlib.util.spec_from_file_location(name, HERE / f"main_{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return getattr(module, name)

    main_classes = [
        load(name)
        for name in (
            "nm_property_tax_rebate",
            "nm_property_tax_rebate_eligible",
            "nm_net_capital_gains_deduction",
        )
    ]

    class main_formulas(Reform):
        def apply(self):
            for variable in main_classes:
                self.update_variable(variable)

    def calculate(situation, name, reform=None):
        simulation = Simulation(situation=situation, reform=reform)
        return np.array(simulation.calculate(name, 2025), dtype=float)

    y = lambda value: {"2025": value}  # noqa: E731
    couples = []
    for _ in range(3_000):
        couples.append(
            {
                "ages": [pick([40, 60, 64, 65, 66, 85]) for _ in range(2)],
                "income": [
                    float(pick([0, 1, 500, 501, 1_000, 3_999, 7_999, 8_000, 8_001, 15_000]))
                    for _ in range(2)
                ],
                "tax": [float(pick([0, 0, 60, 180, 215, 300, 700])) for _ in range(2)],
                "rent": [float(pick([0, 0, 3_000, 6_000, 9_000])) for _ in range(2)],
                "assistance": float(pick([0, 0, 1_500])),
            }
        )

    def build(status):
        """One household per couple; status is JOINT, SEPARATE or UNRELATED."""
        s = {
            k: {}
            for k in ("people", "tax_units", "marital_units", "spm_units", "families", "households")
        }
        for i, c in enumerate(couples):
            ids = [f"p{i}_0", f"p{i}_1"]
            for j, person in enumerate(ids):
                s["people"][person] = {
                    "age": y(c["ages"][j]),
                    "real_estate_taxes": y(c["tax"][j]),
                    "pre_subsidy_rent": y(c["rent"][j]),
                }
            s["households"][f"h{i}"] = {"members": ids, "state_code": y("NM")}
            s["families"][f"f{i}"] = {"members": ids}
            s["spm_units"][f"s{i}"] = {
                "members": ids,
                "housing_assistance": y(c["assistance"]),
            }
            if status == "JOINT":
                s["tax_units"][f"t{i}"] = {
                    "members": ids,
                    "filing_status": y("JOINT"),
                    "nm_modified_gross_income": y(sum(c["income"])),
                }
                s["marital_units"][f"m{i}"] = {"members": ids}
                continue
            for j, person in enumerate(ids):
                s["tax_units"][f"t{i}_{j}"] = {
                    "members": [person],
                    "filing_status": y("SEPARATE" if status == "SEPARATE" else "SINGLE"),
                    "nm_modified_gross_income": y(c["income"][j]),
                }
                if status != "SEPARATE":
                    s["marital_units"][f"m{i}_{j}"] = {"members": [person]}
            if status == "SEPARATE":
                s["marital_units"][f"m{i}"] = {"members": ids}
        return s

    result = {}
    separate = calculate(build("SEPARATE"), "nm_property_tax_rebate").reshape(-1, 2)
    joint = calculate(build("JOINT"), "nm_property_tax_rebate")
    single = calculate(build("UNRELATED"), "nm_property_tax_rebate").reshape(-1, 2)
    old = np.array([np.array(c["ages"]) >= 65 for c in couples])
    result["separate: couples, positive rebates"] = [len(couples), int((separate > 0).sum())]
    result["separate: largest gap from half the joint-return rebate"] = float(
        np.abs(separate - old * joint[:, None] / 2).max()
    )
    sheet = np.array(
        [worksheet(sum(c["tax"]), sum(c["rent"]), sum(c["income"]), True) for c in couples]
    )
    result["separate: largest gap from the printed worksheet"] = float(
        np.abs(separate - old * sheet[:, None]).max()
    )
    sheet_joint = np.array(
        [worksheet(sum(c["tax"]), sum(c["rent"]), sum(c["income"]), False) for c in couples]
    )
    result["joint: largest gap from the printed worksheet"] = float(
        np.abs(joint - old.any(axis=1) * sheet_joint).max()
    )
    unsubsidized = np.array([c["assistance"] == 0 for c in couples])
    main_joint = calculate(build("JOINT"), "nm_property_tax_rebate", main_formulas)
    main_single = calculate(build("UNRELATED"), "nm_property_tax_rebate", main_formulas).reshape(-1, 2)
    main_separate = calculate(build("SEPARATE"), "nm_property_tax_rebate", main_formulas).reshape(-1, 2)
    result["joint and single without a rent subsidy: largest change from main"] = float(
        max(
            np.abs(joint - main_joint)[unsubsidized].max(),
            np.abs(single - main_single)[unsubsidized].max(),
        )
    )
    result["joint with a rent subsidy: returns that change, smallest and largest change"] = [
        int((np.abs(joint - main_joint)[~unsubsidized] > 0.005).sum()),
        float((joint - main_joint)[~unsubsidized].min()),
        float((joint - main_joint)[~unsubsidized].max()),
    ]
    result["separate: returns that change from main"] = int(
        (np.abs(separate - main_separate) > 0.005).sum()
    )

    # The capital gains deduction must not move at all.
    s = {
        k: {}
        for k in ("people", "tax_units", "marital_units", "spm_units", "families", "households")
    }
    units = 0
    for i in range(3_000):
        ids = [f"p{i}_{j}" for j in range(int(rng.integers(1, 5)))]
        for j, person in enumerate(ids):
            s["people"][person] = {
                "age": y(50 if j < 2 else 10),
                "long_term_capital_gains": y(float(pick([0, 0, -2_000, 1_500, 9_000, 2_000_000]))),
                "short_term_capital_gains": y(float(pick([0, 0, -3_000, 2_500]))),
                "non_sch_d_capital_gains": y(float(pick([0, 0, 700]))),
            }
        split = len(ids) > 1 and rng.random() < 0.8
        groups = [[ids[0], *ids[3:]], ids[1:3]] if split else [ids]
        for j, members in enumerate(groups):
            s["tax_units"][f"t{i}_{j}"] = {
                "members": members,
                "filing_status": y(
                    pick(["SEPARATE", "SEPARATE", "SEPARATE", "HEAD_OF_HOUSEHOLD", "SINGLE"])
                    if split
                    else pick(["JOINT", "SEPARATE", "SINGLE"])
                ),
                "nm_business_sale_net_capital_gain": y(float(pick([0, 1_200, 40_000]))),
            }
            units += 1
        if rng.random() < 0.7:  # explicit marital units
            s["marital_units"][f"m{i}"] = {"members": ids[:2]}
            for person in ids[2:]:
                s["marital_units"][f"m{person}"] = {"members": [person]}
        else:  # one unit holds everyone
            s["marital_units"][f"m{i}"] = {"members": ids}
        s["households"][f"h{i}"] = {"members": ids, "state_code": y("NM")}
        s["families"][f"f{i}"] = {"members": ids}
        s["spm_units"][f"s{i}"] = {"members": ids}
    new = calculate(s, "nm_net_capital_gains_deduction")
    before = calculate(s, "nm_net_capital_gains_deduction", main_formulas)
    result["capital gains deduction: tax units, positive, that change from main"] = [
        units,
        int((new > 0).sum()),
        int((new != before).sum()),
    ]

    # The household in the pull request description.
    couples[:] = [
        {"ages": [65, 65], "income": [8_000.0, 8_000.0], "tax": [0.0, 0.0], "rent": [6_000.0, 0.0], "assistance": 0.0}
    ]
    for label, reform in (("before", main_formulas), ("after", None)):
        result[f"example: {label}, separate and joint"] = [
            calculate(build(status), "nm_property_tax_rebate", reform).round(2).tolist()
            for status in ("SEPARATE", "JOINT")
        ]
    print(json.dumps(result, indent=1))
    (OUT / "comparison.json").write_text(json.dumps(result, indent=1) + "\n")


def tail(text, number):
    return "\n".join(text.strip().splitlines()[-number:])


def report():
    lines = []

    def note(label, code, text, number=3):
        lines.append(f"== {label}: exit {code}\n{tail(text, number)}")
        print(lines[-1], flush=True)

    code, text = child("compare")
    note("comparison", code, text, 45)
    for paths in YAML:
        code, text = child("yaml", *paths)
        note("YAML " + pathlib.Path(paths[0]).name, code, text, 3 if code == 0 else 60)
    for name in (
        "nothing broken",
        "separate filers get the whole rebate",
        "each spouse uses only their own amounts",
        "a spouse under 65 is left out of the couple's amounts",
    ):
        code, text = child("broken", name)
        failed = [line for line in text.splitlines() if line.startswith("FAILED")]
        last = text.strip().splitlines()[-1:]
        note(f"broken rule: {name}", code, "\n".join([*failed, *last]), 40)
    for path in PYTEST:
        code, text = child("pytest", path)
        note(path, code, text, 3 if code == 0 else 60)
    (OUT / "check_rebate.txt").write_text("\n".join(lines) + "\n")


mode = sys.argv[1] if len(sys.argv) > 1 else ""
if mode == "yaml":
    sys.exit(run_yaml(sys.argv[2:]))
elif mode == "pytest":
    sys.exit(run_pytest(sys.argv[2]))
elif mode == "broken":
    sys.exit(broken(sys.argv[2]))
elif mode == "compare":
    compare()
else:
    report()
