"""On a GitHub runner: fetch one commit of policyengine-us and print the benefit amounts of a few made-up homes, each in a simulation of its own."""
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


H = []


def add(name, year, state, people, variables, couples=(), household=None):
    """One home. A plain value counts for the year; ("months", value) for each month."""
    def stamp(value):
        if isinstance(value, tuple):
            return {f"{year}-{m:02d}": value[1] for m in range(1, 13)}
        return value if isinstance(value, dict) else {str(year): value}
    names = list(people)
    units = [list(pair) for pair in couples] + [[n] for n in names if not any(n in pair for pair in couples)]
    situation = {
        "people": {n: {k: stamp(v) for k, v in p.items()} for n, p in people.items()},
        "tax_units": {"t": {"members": names}},
        "families": {"f": {"members": names}},
        "spm_units": {"s": {"members": names}},
        "marital_units": {f"m{i}": {"members": u} for i, u in enumerate(units)},
        "households": {"h": {"members": names, "state_code": {str(year): state}, **{k: stamp(v) for k, v in (household or {}).items()}}},
    }
    H.append((name, year, situation, variables))


EACH = "months"
two = [("a", "b")]
ssi = ["ssi"]

def old(ss=0, **more):
    return {"age": 70, "social_security_retirement": 12 * ss, **more}

kid = {"age": 10, "is_blind": True, "is_tax_unit_dependent": True}
for flag in (True, False):
    add(f"blind child of 10, parent earns $3,500, homeless {flag}", 2026, "GA", {"p": {"age": 35, "employment_income": 42000, "own_children_in_household": 1}, "c": dict(kid, own_children_in_household=0)}, ssi + ["is_ssi_ineligible_parent"], household={"is_homeless": flag})
    add(f"two spouses of 70 without income, homeless {flag}", 2026, "GA", {"a": old(), "b": old()}, ssi, two, household={"is_homeless": flag})

partb = ["medicare_part_b_premium", "is_working_disabled_buy_in_for_medicaid", "medicaid_enrolled", "medicaid_category", "msp_part_b_premium_coverage", "medicare_part_b_enrolled"]
job = dict(age=52, is_disabled=True, meets_ssi_disability_criteria=True, months_receiving_social_security_disability=36, medicare_quarters_of_coverage=40, weekly_hours_worked_before_lsr=30, monthly_hours_worked=130)
for state in ("CA", "MS", "IL"):
    add(f"{state} worker with a disability, benefits 1090, wages 2000, 130 hours a month", 2026, state, {"a": dict(job, social_security_disability=13080, employment_income=24000)}, partb)

ct = ["ct_ssp", "ct_ssp_person", "ssi", "ct_ssp_need_standard", "ct_ssp_countable_income"]
add("Connecticut, spouse of 60 without income", 2026, "CT", {"a": old(rent=5400), "b": {"age": 60, "rent": 5400}}, ct, two)
add("Connecticut couple, one on $1,300, $300 of rent each", 2026, "CT", {"a": old(1300, rent=3600), "b": old(rent=3600)}, ct, two)

work = dict(age=45, is_disabled=True, meets_ssi_disability_criteria=True, weekly_hours_worked_before_lsr=30)
add("Illinois worker, wages 1800, SSI 486.50 entered", 2026, "IL", {"a": dict(work, employment_income=21600, ssi=(EACH, 486.5))}, ["il_hbwd_premium", "medicaid_category", "is_optional_senior_or_disabled_for_medicaid", "is_ssi_recipient_for_medicaid"])
add("Indiana resident, declines SSI, no income", 2026, "IN", {"a": old(in_resides_in_licensed_residential_facility=(EACH, True), bank_account_assets=1000, medicaid_enrolled=True, takes_up_ssi_if_eligible=False)}, ["in_ssp", "ssi"])


def values(sim, variable, period):
    got = sim.calculate(variable, period)
    return got.decode_to_str() if hasattr(got, "decode_to_str") else got


def show(value):
    return str(value) if isinstance(value, str) or getattr(value, "dtype", None) is not None and value.dtype.kind in "SUO" else round(float(value), 4)


for name, year, situation, variables in H:
    try:
        sim = Simulation(situation=situation)
        print(f"\n## {name} | {year}", flush=True)
        for variable in variables:
            definition = sim.tax_benefit_system.variables[variable]
            if definition.definition_period == "month":
                rows = [[show(v) for v in values(sim, variable, f"{year}-{m:02d}")] for m in range(1, 13)]
                total = [round(sum(column), 2) if not isinstance(column[0], str) else column[0] for column in zip(*rows)]
                runs = []
                for m, row in enumerate(rows, 1):
                    if runs and runs[-1][1] == row:
                        runs[-1][0][1] = m
                    else:
                        runs.append([[m, m], row])
                print(f"  {variable}: year {total}; " + "; ".join(f"months {a}-{b} {row}" for (a, b), row in runs))
            else:
                print(f"  {variable}: {[show(v) for v in values(sim, variable, str(year))]}")
    except Exception as error:
        print(f"  FAILED {name}: {type(error).__name__} {str(error)[:300]}", flush=True)
print("\ndone")
