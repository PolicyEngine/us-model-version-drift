"""On a GitHub runner: fetch one commit of policyengine-us and print the child care amounts of a few made-up homes, each in a simulation of its own."""
import json, os, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
CHANGE = os.environ["CHANGE"]
TREE = "/w/change-tree"
if len(sys.argv) < 2:
    subprocess.run(["git", "init", "-q", TREE], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", CHANGE]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", TREE, "checkout", "-q", "FETCH_HEAD"], check=True)
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{TREE!r}]; sys.argv=[{__file__!r},'go']; runpy.run_path({__file__!r}, run_name='__main__')"
    sys.exit(subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode)

print("commit", subprocess.run(["git", "-C", TREE, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), flush=True)
import importlib.metadata, re
import policyengine_core, policyengine_us
from policyengine_us import Simulation

print("policyengine-us", re.search(r'^version = "(.*)"', open(f"{TREE}/pyproject.toml").read(), re.M).group(1), "core", CORE.split("core-")[-1], policyengine_us.__file__)


def home(state, people, unit=None, household=None):
    names = list(people)
    return {
        "people": people,
        "tax_units": {"t": {"members": names}},
        "families": {"f": {"members": names}},
        "spm_units": {"s": {"members": names, **(unit or {})}},
        "households": {"h": {"members": names, "state_code": {str(YEAR[0]): state}, **(household or {})}},
    }


def months(value, *years):
    return {f"{y}-{m:02d}": value for y in years for m in range(1, 13)}


def worker(pay, hours=40, age=30, **more):
    return {"age": age, "employment_income": pay, "weekly_hours_worked_before_lsr": hours, **more}


def child(age, **more):
    return {"age": age, "is_tax_unit_dependent": True, **more}


Y = lambda value, *years: {str(y): value for y in years}


def dated(people, *years):
    return {n: {k: (v if isinstance(v, dict) else Y(v, *years)) for k, v in p.items()} for n, p in people.items()}


H = []
YEAR = [2026]


def add(name, year, state, people, unit, variables, household=None):
    years = [year]
    YEAR[0] = year
    H.append((name, year, home(state, dated(people, *years), {k: (v if isinstance(v, dict) else Y(v, *years)) for k, v in unit.items()}, {k: Y(v, *years) for k, v in (household or {}).items()}), variables))


BILL = "spm_unit_pre_subsidy_childcare_expenses"
OWN = "pre_subsidy_childcare_expenses"
nd = ["nd_ccap", "nd_ccap_copay"]
add("nd one bill", 2026, "ND", {"p": worker(41_000), "a": child(4, childcare_hours_per_week=40), "b": child(4, childcare_hours_per_week=40)}, {BILL: 19_200}, nd)
add("nd each child's charge", 2026, "ND", {"p": worker(41_000), "a": child(4, childcare_hours_per_week=40, **{OWN: 1_200}), "b": child(4, childcare_hours_per_week=40, **{OWN: 18_000})}, {}, nd)
add("nd one bill and each child's charge", 2026, "ND", {"p": worker(41_000), "a": child(4, childcare_hours_per_week=40, **{OWN: 1_200}), "b": child(4, childcare_hours_per_week=40, **{OWN: 18_000})}, {BILL: 19_200}, nd)
nm = ["nm_ccap", "nm_ccap_monthly_rate"]
add("nm no hours", 2026, "NM", {"p": worker(30_000), "a": child(4)}, {BILL: 12_000}, nm)
add("nm hours 40", 2026, "NM", {"p": worker(30_000), "a": child(4, childcare_hours_per_week=40)}, {BILL: 12_000}, nm)
ut = ["ut_ccap", "ut_ccap_market_rate", "ut_ccap_copay"]
for year in (2026, 2027):
    add("ut care 40, work 20", year, "UT", {"p": worker(24_000, 20), "a": child(3, childcare_hours_per_week=40)}, {BILL: 12_000}, ut)
    add("ut care 20, work 20", year, "UT", {"p": worker(24_000, 20), "a": child(3, childcare_hours_per_week=20)}, {BILL: 12_000}, ut)
    add("ut care 40, work 40", year, "UT", {"p": worker(24_000, 40), "a": child(3, childcare_hours_per_week=40)}, {BILL: 12_000}, ut)
mo = ["mo_ccs", "mo_ccs_copay", "mo_ccs_adjusted_income", "spm_unit_fpg"]
baby = child(0, childcare_attending_days_per_month=20, childcare_hours_per_day=10, childcare_days_per_week=5)
add("mo 2800 kept Traditional", 2026, "MO", {"p": worker(33_600), "a": baby}, {BILL: 36_000, "mo_ccs_enrolled": months(True, 2026), "mo_ccs_assigned_fee_tier": {"2026-01": 7}}, mo, {"county": "JACKSON_COUNTY_MO"})
add("mo 2690 enrolled, chart", 2026, "MO", {"p": worker(32_280), "a": baby}, {BILL: 36_000, "mo_ccs_enrolled": months(True, 2026)}, mo, {"county": "JACKSON_COUNTY_MO"})
add("mo 2500 enrolled, chart", 2025, "MO", {"p": worker(30_000), "a": baby}, {BILL: 36_000, "mo_ccs_enrolled": months(True, 2025)}, mo, {"county": "JACKSON_COUNTY_MO"})
mn = ["mn_ccap", "mn_ccap_copay", "mn_ccap_income_eligible", "mn_ccap_max_rate"]
kids = {"a": child(0, childcare_hours_per_week=45), "b": child(1, childcare_hours_per_week=45)}
add("mn applicant", 2025, "MN", {"p": worker(55_000), **kids}, {BILL: 24_000, "mn_ccap_enrolled": months(False, 2025)}, mn + ["hhs_smi"], {"county": "HENNEPIN_COUNTY_MN"})
add("mn applicant", 2026, "MN", {"p": worker(55_000), **kids}, {BILL: 24_000, "mn_ccap_enrolled": months(False, 2026)}, mn + ["hhs_smi"], {"county": "HENNEPIN_COUNTY_MN"})
add("mn applicant, median of October 2025", 2025, "MN", {"p": worker(55_000), **kids}, {BILL: 24_000, "mn_ccap_enrolled": months(False, 2025), "hhs_smi": 120_958}, mn + ["hhs_smi"], {"county": "HENNEPIN_COUNTY_MN"})
co = ["co_ccap_subsidy", "co_ccap_parent_fee", "co_ccap_countable_income", "co_ccap_maximum_monthly_payment"]
ward = child(4, childcare_hours_per_week=40, childcare_days_per_week=5, **{OWN: 12_000})
add("co partnership", 2026, "CO", {"p": {"age": 30, "partnership_income": 40_000, "weekly_hours_worked_before_lsr": 40}, "a": ward}, {}, co, {"county": "DENVER_COUNTY_CO"})
add("co self-employed", 2026, "CO", {"p": {"age": 30, "self_employment_income": 40_000, "weekly_hours_worked_before_lsr": 40}, "a": ward}, {}, co, {"county": "DENVER_COUNTY_CO"})
ct = ["ct_c4k", "ct_c4k_family_fee", "ct_c4k_countable_income", "hhs_smi"]
for year in (2024, 2026):
    add("ct with child of 20", year, "CT", {"p": worker(43_200, age=45), "g": child(20, employment_income=18_000), "a": child(4, childcare_hours_per_week=40)}, {BILL: 24_000}, ct)
    add("ct child of 20 without wages", year, "CT", {"p": worker(43_200, age=45), "g": child(20), "a": child(4, childcare_hours_per_week=40)}, {BILL: 24_000}, ct)
    add("ct parent and child of 4 alone", year, "CT", {"p": worker(43_200, age=45), "a": child(4, childcare_hours_per_week=40)}, {BILL: 24_000}, ct)
nh = ["nh_ccap", "nh_ccap_cost_share", "nh_ccap_payment_rate", "spm_unit_fpg"]
mother = worker(30_000, person_id=11)
nine = child(9, person_id=16, parent_1_id=11, parent_2_id=19, **{OWN: 13_000})
add("nh with partner", 2026, "NH", {"p": mother, "x": child(28, person_id=12), "a": nine}, {}, nh)
add("nh with partner, entry unmarried partner", 2026, "NH", {"p": mother, "x": child(28, person_id=12, is_unmarried_partner_of_household_head=True), "a": nine}, {}, nh)
add("nh mother and child alone", 2026, "NH", {"p": mother, "a": nine}, {}, nh)

full = child(9, person_id=16, parent_1_id=11, parent_2_id=19, **{OWN: 13_000, "nh_ccap_service_level": {"2026-07": "FULL_TIME", "2026-08": "FULL_TIME"}})
add("nh alone, full-time in July and August", 2026, "NH", {"p": mother, "a": full}, {}, nh)
add("ct with child of 20, no other child's care hours changed, bill 12000", 2024, "CT", {"p": worker(43_200, age=45), "g": child(20, employment_income=18_000), "a": child(4, childcare_hours_per_week=40)}, {BILL: 12_000}, ct)
AGAIN = ("nd one bill and", "nh alone")
H = [h for h in H if h[1] != 2026 or h[0].startswith(AGAIN)]
for name, year, situation, variables in H:
    try:
        sim = Simulation(situation=situation)
        print(f"\n## {name} | {year}", flush=True)
        for variable in variables:
            definition = sim.tax_benefit_system.variables[variable]
            if definition.definition_period == "month":
                rows = [[round(float(v), 2) for v in sim.calculate(variable, f"{year}-{m:02d}")] for m in range(1, 13)]
                total = [round(sum(column), 2) for column in zip(*rows)]
                runs = []
                for m, row in enumerate(rows, 1):
                    if runs and runs[-1][1] == row:
                        runs[-1][0][1] = m
                    else:
                        runs.append([[m, m], row])
                print(f"  {variable}: year {total}; " + "; ".join(f"months {a}-{b} {row}" for (a, b), row in runs))
            else:
                print(f"  {variable}: {[round(float(v), 2) for v in sim.calculate(variable, str(year))]}")
    except Exception as error:
        print(f"  FAILED {name}: {type(error).__name__} {str(error)[:300]}", flush=True)
print("\ndone")
