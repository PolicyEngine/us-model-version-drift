import copy, importlib.util, os, sys
import numpy as np
import pandas as pd
import pytest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
FILE = os.path.join(ROOT, "policyengine_us/tests/test_head_start_school_meal_qualifying_months.py")
code = pytest.main(["-q", "-p", "no:cacheprovider", "--rootdir=" + ROOT, FILE])
print("PYTEST exit", int(code), flush=True)

import policyengine_core, policyengine_us
from policyengine_core.reforms import Reform
from policyengine_us import CountryTaxBenefitSystem, Simulation
from policyengine_us.model_api import Variable
from policyengine_us.variables.gov.usda.snap.snap_region import SNAPRegion
print("core", policyengine_core.__file__)
spec = importlib.util.spec_from_file_location("hs", FILE)
hs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hs)
Y = hs.YEAR


def attempt(label, make, variable, period):
    try:
        got = np.round(np.asarray(make().calculate(variable, period), dtype=float), 2).tolist()
        print("  OK    ", label, variable, period, got, flush=True)
        return True
    except Exception as error:
        print("  RAISES", label, variable, period, type(error).__name__, str(error)[:160].replace("\n", " "), flush=True)
        return False


def without_region(situation):
    situation = copy.deepcopy(situation)
    for home in situation["households"].values():
        home.pop("snap_region_str", None)
    return situation


print("ALARM: each line with the region must raise, each line without it must not")
reform = hs.read_snap_now_and_change_more_from_2026
for variable in ["is_early_head_start_eligible", "school_meal_daily_subsidy"]:
    s = hs.puerto_rico_and_georgia_with_supplied_values()
    attempt("reform, region NONE  ", lambda: hs.reformed_simulation(reform, s), variable, Y)
    attempt("reform, no region    ", lambda: hs.reformed_simulation(reform, without_region(s)), variable, Y)
s = hs.puerto_rico_and_georgia()
attempt("families, region NONE", lambda: Simulation(situation=s), "snap", f"{Y}-01")
attempt("families, no region  ", lambda: Simulation(situation=without_region(s)), "snap", f"{Y}-01")
s4 = hs.puerto_rico_and_georgia_since_2024(hs.SNAP_FROM_OCTOBER)
attempt("since 2024, region NONE", lambda: Simulation(situation=s4), "snap", f"{Y - 1}-12")
attempt("since 2024, no region  ", lambda: Simulation(situation=without_region(s4)), "snap", f"{Y - 1}-12")

yaml_hs = {
    "people": {
        "pr": {"age": {2022: 4}, "is_head_start_eligible": {2022: True}, "is_early_head_start_eligible": {2022: True}},
        "ga": {"age": {2022: 30}, "employment_income": {2022: 80_000}, "is_head_start_eligible": {2022: False}, "is_early_head_start_eligible": {2022: False}},
    },
    "spm_units": {
        "pr_unit": {"members": ["pr"], "tanf": {2022: 0}},
        "ga_unit": {"members": ["ga"], "tanf": {2022: 0}, "receives_snap": {"2022-10": True, "2022-11": True, "2022-12": True}},
    },
    "households": {
        "pr_home": {"members": ["pr"], "state_code": {2022: "PR"}, "snap_region_str": {2022: "NONE"}},
        "ga_home": {"members": ["ga"], "state_code": {2022: "GA"}, "snap_region_str": {2022: "CONTIGUOUS_US"}},
    },
}
attempt("Head Start YAML, region NONE", lambda: Simulation(situation=yaml_hs), "head_start_qualifying_months", 2022)
attempt("Head Start YAML, no region  ", lambda: Simulation(situation=without_region(yaml_hs)), "head_start_qualifying_months", 2022)
yaml_sm = {
    "people": {
        "pr_child": {"age": {2025: 8}, "is_in_k12_school": {2025: True}},
        "ga_parent": {"age": {2025: 30}, "employment_income": {2025: 80_000}},
        "ga_child": {"age": {2025: 8}, "is_in_k12_school": {2025: True}},
    },
    "spm_units": {
        "pr_unit": {"members": ["pr_child"], "tanf": {2025: 0}, "school_meal_fpg": {2025: 21_000}, "school_meal_tier": {2025: "FREE"}},
        "ga_unit": {"members": ["ga_parent", "ga_child"], "tanf": {2025: 0}, "school_meal_fpg": {2025: 21_000}, "school_meal_tier": {2025: "FREE"}, "receives_snap": {"2025-10": True, "2025-11": True, "2025-12": True}},
    },
    "households": {
        "pr_home": {"members": ["pr_child"], "state_code": {2025: "PR"}, "state_group_str": {2025: "CONTIGUOUS_US"}, "snap_region_str": {2025: "NONE"}},
        "ga_home": {"members": ["ga_parent", "ga_child"], "state_code": {2025: "GA"}, "state_group_str": {2025: "CONTIGUOUS_US"}, "snap_region_str": {2025: "CONTIGUOUS_US"}},
    },
}
attempt("school meal YAML, region NONE", lambda: Simulation(situation=yaml_sm), "school_meal_categorical_eligibility_months", 2025)
attempt("school meal YAML, no region  ", lambda: Simulation(situation=without_region(yaml_sm)), "school_meal_categorical_eligibility_months", 2025)


class main_region(Reform):
    """The region formula on main, which has no entry for Puerto Rico."""

    def apply(self):
        class snap_region(Variable):
            def formula(household, period):
                state_group = household("state_group", period)
                mapped_values = (
                    pd.Series(state_group.decode_to_str())
                    .map({"AK": SNAPRegion.AK_URBAN, **{k: v for k, v in SNAPRegion._member_map_.items()}})
                    .values
                )
                return SNAPRegion.encode(mapped_values)

        self.update_variable(snap_region)


OLD = CountryTaxBenefitSystem(reform=main_region)


def family(states, year, alone=False, **unit):
    out = {"people": {}, "spm_units": {}, "households": {}, "tax_units": {}, "families": {}, "marital_units": {}}
    for state in states:
        members = [f"{state}_parent"] + ([] if alone else [f"{state}_child"])
        out["people"][members[0]] = {"age": {year: 65 if alone else 35}, "employment_income": {year: 0 if alone else 12_000}}
        out["marital_units"][f"{state}_m"] = {"members": [members[0]]}
        if not alone:
            out["people"][members[1]] = {"age": {year: 8}}
            out["marital_units"][f"{state}_c"] = {"members": [members[1]]}
        for group in ["tax_units", "families"]:
            out[group][f"{state}_{group}"] = {"members": members}
        out["spm_units"][f"{state}_u"] = {"members": members, "takes_up_snap_if_eligible": {year: True}, **(unit if state == "PR" else {})}
        out["households"][f"{state}_h"] = {"members": members, "state_code": {year: state}}
    return out


print("BEFORE (main's region formula) AND AFTER")
rows = [
    ("PR, $1,000 a month", family(["PR"], 2026), "snap", "2026-01"),
    ("PR, $1,000 a month", family(["PR"], 2026), "snap", 2026),
    ("PR beside TX", family(["PR", "TX"], 2026), "snap", "2026-01"),
    ("TX alone", family(["TX"], 2026), "snap", "2026-01"),
    ("PR beside TX, FY2027", family(["PR", "TX"], 2026), "snap", "2026-10"),
    ("PR, $100 entered", family(["PR"], 2026, snap={"2026-01": 100}), "snap", "2026-01"),
    ("GU HI AK VI, one person", family(["GU", "HI", "AK", "VI"], 2026, alone=True), "snap_max_allotment", "2026-01"),
    ("PR", family(["PR"], 2026), "is_medicaid_eligible", 2026),
    ("PR", family(["PR"], 2027), "is_medicaid_eligible", 2027),
    ("PR", family(["PR"], 2026), "household_net_income", 2026),
    ("PR", family(["PR"], 2027), "household_net_income", 2027),
    ("PR beside TX", family(["PR", "TX"], 2026), "household_net_income", 2026),
    ("MP, $1,000 a month", family(["MP"], 2026), "snap", "2026-01"),
]
for label, situation, variable, period in rows:
    attempt("before " + label, lambda: Simulation(situation=copy.deepcopy(situation), tax_benefit_system=OLD), variable, period)
    attempt("after  " + label, lambda: Simulation(situation=copy.deepcopy(situation)), variable, period)
print("YAML cases that raise under main's region formula: see the lines above")
sys.exit(int(code))
