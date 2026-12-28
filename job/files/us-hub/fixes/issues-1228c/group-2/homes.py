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

# 1. The federal asset test
az = ["az_ccap", "az_ccap_eligible", "is_ccdf_asset_eligible"]
azkid = lambda age, **more: kid(age, childcare_attending_days_per_month=20, az_ccap_provider_type="CENTER", **more)
for label, person, unit in (("no assets", {}, {}), ("1.2 million in the bank, no total", {"bank_account_assets": 1_200_000}, {}), ("1.2 million as the total", {}, {"spm_unit_assets": 1_200_000}),
                            ("900,000 in the bank, no total", {"bank_account_assets": 900_000}, {}), ("600,000 bank, 600,000 stock, no total", {"bank_account_assets": 600_000, "stock_assets": 600_000}, {})):
    add(f"ASSETS AZ parent 24000, child 4, {label}", "AZ", {"p": adult(employment_income=24_000, weekly_hours_worked_before_lsr=40, **person), "c": azkid(4)}, az, yearly={BILL: 12_000, **unit})
add("ASSETS CO Denver, 1.2 million in the bank, no total", "CO", {"p": adult(employment_income=24_000, weekly_hours_worked_before_lsr=40, bank_account_assets=1_200_000), "c": kid(4)}, ["co_ccap_subsidy", "co_ccap_asset_eligible", "is_ccdf_asset_eligible"], yearly={BILL: 18_000}, county="DENVER_COUNTY_CO")

# 2. Colorado's rates before October 2024
co = ["co_ccap_subsidy", "co_ccap_maximum_monthly_payment", "co_ccap_parent_fee", "co_ccap_full_time_daily_rate"]
for county in ("LARIMER_COUNTY_CO", "DENVER_COUNTY_CO"):
    for year in (2023, 2024, 2025):
        add(f"RATES CO {county} infant, bill 24000, {year}", "CO", {"p": adult(employment_income=24_000, weekly_hours_worked_before_lsr=40), "c": kid(0)}, co, yearly={BILL: 24_000}, county=county, year=year)

# 3 to 5. D.C.
dc = ["dc_ccsp", "dc_ccsp_eligible", "dc_ccsp_copay", "dc_ccsp_qualified_activity_eligible", "dc_ccsp_qualified_need_eligible", "dc_ccsp_income_eligible", "dc_ccsp_income_test_waived"]
care = lambda age, days=10, **more: kid(age, childcare_attending_days_per_month=days, dc_ccsp_childcare_provider_category="CHILD_CENTER", dc_ccsp_schedule_type="FULL_TIME_TRADITIONAL", **more)
for label, relative, wages in (("relative 64", {"age": 64}, 0), ("relative 50", {"age": 50}, 0), ("no work of relative 50 with a disability", {"age": 50, "is_disabled": True}, 0), ("relative 64, parent works", {"age": 64}, 24_000)):
    add(f"RELATIVE DC toddler names the parent of 30 with wages {wages}, {label}", "DC", {"p": adult(person_id=1, employment_income=wages), "r": dict(person_id=2, employment_income=16_000, **relative), "c": care(1, person_id=3, parent_1_id=1)}, dc, yearly={BILL: 36_000}, returns=[["p", "c"], ["r"]])
for label, wages, days in (("second parent without work", 0, 10), ("second parent works", 24_000, 10), ("second parent without work, toddler not in care", 0, 0)):
    add(f"FAMILIES DC parent of 35 with 24000 and child 8, {label}", "DC", {"a": adult(35, person_id=1, employment_income=24_000), "x": care(8, person_id=2, parent_1_id=1), "b": adult(28, person_id=3, employment_income=wages), "y": care(1, days, person_id=4, parent_1_id=3)}, dc, yearly={BILL: 40_000}, returns=[["a", "x"], ["b", "y"]])
for label, wages, unit in (("on TANF, sister 45000", 45_000, {"receives_tanf": True}), ("not on TANF, sister 45000", 45_000, {}), ("on TANF, sister 90000", 90_000, {"receives_tanf": True}), ("on TANF, sister 30000", 30_000, {"receives_tanf": True})):
    add(f"COPAY DC parent with 3000 of wages {label}", "DC", {"p": adult(person_id=1, employment_income=3_000), "c": care(1, person_id=2, parent_1_id=1), "r": adult(33, person_id=3, employment_income=wages)}, [*dc, "dc_ccsp_countable_income", "is_tanf_enrolled"], unit, yearly={BILL: 36_000}, returns=[["p", "c"], ["r"]])

# 6. Nebraska
ne = ["ne_child_care_subsidy", "ne_child_care_subsidy_eligible", "ne_child_care_subsidy_family_fee", "ne_child_care_subsidy_maximum_provider_rate", "ne_child_care_subsidy_covered_charge"]
inhome = lambda age, **more: kid(age, ne_child_care_subsidy_provider_type="LICENSE_EXEMPT_IN_HOME", childcare_attending_days_per_month=4, **more)
for label, a, b in (("ten hours on one day each", (10, 1), (10, 1)), ("one child ten hours, one five", (10, 1), (5, 1)), ("one child two days, one one day", (10, 2), (10, 1))):
    hours = lambda t: {"childcare_hours_per_day": t[0], "childcare_days_per_week": t[1], "childcare_hours_per_week": t[0] * t[1]}
    add(f"DAYS NE two in-home children, {label}", "NE", {"p": adult(employment_income=20_000, weekly_hours_worked_before_lsr=40), "c": inhome(4, **hours(a)), "d": inhome(6, **hours(b))}, ne, {"ne_child_care_subsidy_nontraditional_hours": True}, yearly={BILL: 24_000})
for days in (21, 16):
    add(f"ABSENCES NE child of 4 in a center, {days} attended days", "NE", {"p": adult(employment_income=20_000, weekly_hours_worked_before_lsr=40), "c": kid(4, ne_child_care_subsidy_provider_type="CENTER", childcare_attending_days_per_month=days, childcare_hours_per_day=8, childcare_days_per_week=5, childcare_hours_per_week=40)}, ne, yearly={BILL: 24_000})

# 7 and 8. Connecticut
ct = ["ct_c4k", "ct_c4k_eligible", "ct_c4k_meets_activity_test", "ct_c4k_income_eligible", "ct_c4k_countable_income", "ct_c4k_family_fee"]
ctkid = lambda: kid(4, childcare_hours_per_week=40, ct_c4k_provider_type="CENTER")
sizes = lambda parents: {**parents, "c": ctkid(), "d": kid(14), "e": kid(15)}
for label, person in (("business 62000, specified service", {"sstb_self_employment_income": 62_000}), ("business 62000, other", {"self_employment_income": 62_000}), ("wages 62000", {"employment_income": 62_000}),
                      ("business 61000, specified service, and wages 1000", {"sstb_self_employment_income": 61_000, "employment_income": 1_000})):
    add(f"BUSINESS CT parent and three children, {label}", "CT", sizes({"p": adult(38, **person)}), ct, yearly={BILL: 15_600}, county="NEW_LONDON_COUNTY_CT")
for year, wages in ((2023, 78_000), (2023, 64_800), (2023, 60_000), (2024, 78_000), (2025, 58_800), (2026, 58_800), (2022, 58_800)):
    add(f"DATES CT four people with {wages}, {year}", "CT", sizes({"p": adult(38, employment_income=wages)}), [*ct, "hhs_smi"], yearly={BILL: 15_600}, county="NEW_LONDON_COUNTY_CT", year=year)

# 9. Arizona
for label, first, second, unit in (("one bill of 10800", {}, {}, {BILL: 10_800}), ("each child's own charge", {"pre_subsidy_childcare_expenses": 7_200}, {"pre_subsidy_childcare_expenses": 3_600}, {})):
    add(f"BILL AZ children of 4 and 13, {label}", "AZ", {"p": adult(employment_income=24_000, weekly_hours_worked_before_lsr=40), "c": azkid(4, **first), "d": azkid(13, **second)}, ["az_ccap", "az_ccap_copay", "az_ccap_eligible_child", "az_ccap_max_reimbursement"], yearly=unit)

# 10. New Mexico
for age in (0, 4):
    add(f"ENHANCED NM child of {age} in a two-star center, 40 hours", "NM", {"p": adult(employment_income=24_000, weekly_hours_worked_before_lsr=40), "c": kid(age, childcare_hours_per_week=40, nm_ccap_provider_type="CENTER", nm_ccap_focus_level="TWO_STAR")}, ["nm_ccap", "nm_ccap_monthly_rate"], yearly={BILL: 24_000})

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
