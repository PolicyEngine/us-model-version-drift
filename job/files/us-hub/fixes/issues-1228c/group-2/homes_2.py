"""On a GitHub runner: fetch one commit of policyengine-us and print the child care aid of a few made-up homes, each in a simulation of its own."""
import os, re, subprocess, sys, time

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
import policyengine_us
from policyengine_us import Simulation

print("policyengine-us", re.search(r'^version = "(.*)"', open(f"{TREE}/pyproject.toml").read(), re.M).group(1), "core", CORE.split("core-")[-1], policyengine_us.__file__)
H = []


def add(name, state, people, variables, unit=None, yearly=None, county=None, returns=None, couples=(), year=2026, monthly=()):
    """unit: SPM unit entries for each month; yearly: for the year. returns: the members of each tax return. monthly: people's entries by month."""
    names = list(people)
    returns = returns or [names]
    single = [[n] for n in names if not any(n in c for c in couples)]
    months = lambda v: {f"{year}-{m:02d}": v for m in range(1, 13)}
    H.append((name, year, {
        "people": {n: {k: (months(v) if k in MONTHLY else {str(year): v}) for k, v in p.items()} for n, p in people.items()},
        "tax_units": {f"t{i}": {"members": m} for i, m in enumerate(returns)},
        "marital_units": {f"m{i}": {"members": list(m)} for i, m in enumerate([*couples, *single])},
        "families": {"f": {"members": names}},
        "spm_units": {"s": {"members": names, **{k: months(v) for k, v in (unit or {}).items()}, **{k: {str(year): v} for k, v in (yearly or {}).items()}}},
        "households": {"h": {"members": names, "state_code": {str(year): state}, **({"county": {str(year): county}} if county else {})}},
    }, variables))


MONTHLY = {"dc_ccsp_childcare_provider_category", "dc_ccsp_schedule_type", "nm_ccap_provider_type", "nm_ccap_focus_level", "az_ccap_provider_type", "ct_c4k_provider_type", "ne_child_care_subsidy_provider_type"}
BILL = "spm_unit_pre_subsidy_childcare_expenses"
adult = lambda age=30, **more: {"age": age, **more}
kid = lambda age=8, **more: {"age": age, "is_tax_unit_dependent": True, **more}

dc = ["dc_ccsp", "dc_ccsp_eligible", "dc_ccsp_copay", "dc_ccsp_qualified_activity_eligible", "dc_ccsp_qualified_need_eligible", "dc_ccsp_income_eligible", "dc_ccsp_income_test_waived", "dc_ccsp_caregiver"]
care = lambda age, days=10, **more: kid(age, childcare_attending_days_per_month=days, dc_ccsp_childcare_provider_category="CHILD_CENTER", dc_ccsp_schedule_type="FULL_TIME_TRADITIONAL", **more)
for label, relative, one, two in (("grandmother 64, no parent works", {"age": 64}, 0, 0), ("grandmother 61, no parent works", {"age": 61}, 0, 0), ("grandmother 61 with a disability, no parent works", {"age": 61, "is_disabled": True}, 0, 0),
                                  ("grandmother 64, one parent works", {"age": 64}, 24_000, 0), ("grandmother 64, both work", {"age": 64}, 24_000, 12_000),
                                  ("grandmother 61 with a disability, parents earn 150000", {"age": 61, "is_disabled": True}, 100_000, 50_000), ("grandmother 61, parents earn 150000", {"age": 61}, 100_000, 50_000)):
    add(f"RELATIVE DC toddler names both parents, {label}", "DC", {"p": adult(30, person_id=1, employment_income=one), "q": adult(31, person_id=4, employment_income=two), "r": dict(person_id=2, employment_income=16_000, **relative), "c": care(1, person_id=3, parent_1_id=1, parent_2_id=4)}, dc, yearly={BILL: 36_000}, returns=[["p", "q", "c"], ["r"]], couples=[("p", "q")])
ctkid = lambda: kid(4, childcare_hours_per_week=40, ct_c4k_provider_type="CENTER")
for label, person in (("1.2 million in the bank, no total", {"bank_account_assets": 1_200_000}), ("no assets", {})):
    add(f"ASSETS CT parent 30000, child 4, {label}", "CT", {"p": adult(employment_income=30_000, **person), "c": ctkid()}, ["ct_c4k", "ct_c4k_eligible", "is_ccdf_asset_eligible"], yearly={BILL: 15_600}, county="NEW_LONDON_COUNTY_CT")
for label, wages in (("no second parent's wages", 0), ("second parent earns 12000", 12_000)):
    add(f"BUSINESS CT two parents, specified service business 62000, {label}", "CT", {"p": adult(38, sstb_self_employment_income=62_000), "q": adult(38, employment_income=wages), "c": ctkid(), "d": kid(14)}, ["ct_c4k", "ct_c4k_eligible", "ct_c4k_family_fee", "ct_c4k_countable_income"], yearly={BILL: 15_600}, county="NEW_LONDON_COUNTY_CT", couples=[("p", "q")])
for star in ("TWO_STAR", "FIVE_STAR"):
    add(f"ENHANCED NM infant, center {star}, 40 hours, bill 36000", "NM", {"p": adult(employment_income=24_000, weekly_hours_worked_before_lsr=40), "c": kid(0, childcare_hours_per_week=40, nm_ccap_provider_type="CENTER", nm_ccap_focus_level=star)}, ["nm_ccap", "nm_ccap_monthly_rate"], yearly={BILL: 36_000})
azkid = lambda age, **more: kid(age, childcare_attending_days_per_month=20, az_ccap_provider_type="CENTER", **more)
for count in (6, 7):
    add(f"BILL AZ {count} children of 4 at 400 a month, one bill", "AZ", {"p": adult(employment_income=24_000, weekly_hours_worked_before_lsr=40), **{f"c{i}": azkid(4) for i in range(count)}}, ["az_ccap", "az_ccap_copay"], yearly={BILL: 4_800 * count})

for name, year, situation, variables in H:
    print(f"\n## {name}", flush=True)
    try:
        sim = Simulation(situation=situation)
        for variable in variables:
            if sim.tax_benefit_system.variables[variable].definition_period == "month":
                rows = [[round(float(v), 2) for v in sim.calculate(variable, f"{year}-{m:02d}")] for m in range(1, 13)]
                runs = []
                for m, row in enumerate(rows, 1):
                    if runs and runs[-1][1] == row:
                        runs[-1][0][1] = m
                    else:
                        runs.append([[m, m], row])
                print(f"  {variable}: year {[round(sum(c), 2) for c in zip(*rows)]}; " + "; ".join(f"months {a}-{b} {row}" for (a, b), row in runs))
            else:
                print(f"  {variable}: {[round(float(v), 2) for v in sim.calculate(variable, str(year))]}")
    except Exception as error:
        print("  ERROR", type(error).__name__, str(error)[:400])
