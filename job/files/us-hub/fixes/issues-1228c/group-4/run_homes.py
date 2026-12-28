"""On a GitHub runner: fetch one commit of policyengine-us and print the amounts of a few made-up homes, each in a simulation of its own."""
import os, subprocess, sys, time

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
import re
import policyengine_core, policyengine_us
from policyengine_us import CountryTaxBenefitSystem, Simulation

print("policyengine-us", re.search(r'^version = "(.*)"', open(f"{TREE}/pyproject.toml").read(), re.M).group(1), "core", CORE.split("core-")[-1], policyengine_us.__file__, policyengine_core.__file__)
YEARS = (2022, 2023, 2024, 2025, 2026, 2027, 2028, 2029)


def dated(values, years):
    return {k: (v if isinstance(v, dict) else {str(y): v for y in years}) for k, v in values.items()}


def by_year(**values):
    return {k[1:]: v for k, v in values.items()}


H = []


def add(name, year, state, groups, variables, years=None, unit=None, household=None, tax=None):
    """groups: a list of tax units, each a dict of people. All live in one household and SPM unit."""
    years = years or [year]
    people, taxes = {}, {}
    for number, members in enumerate(groups):
        for person, values in members.items():
            people[person] = dated(values, years)
        taxes[f"t{number}"] = {"members": list(members), **dated((tax or {}).get(number, {}), years)}
    names = list(people)
    H.append((name, year, {
        "people": people,
        "tax_units": taxes,
        "families": {"f": {"members": names}},
        "marital_units": {f"m{n}": {"members": [n]} for n in names},
        "spm_units": {"s": {"members": names, **dated(unit or {}, years)}},
        "households": {"h": {"members": names, "state_code": {str(y): state for y in years}, **dated(household or {}, years)}},
    }, variables))


def child(age, **more):
    return {"age": age, "is_tax_unit_dependent": True, **more}


# Montana: a claim of June 14, 2026 that used its twelve weeks in 2026.
claim = {"age": 40, "mt_ui_high_quarter_wages": 29_000, "mt_ui_second_high_quarter_wages": 18_000, "mt_ui_base_period_wages": 47_000, "mt_ui_gross_weekly_earnings": 0,
         "weeks_unemployed": {"2026": 13, "2027": 12}, "unemployment_insurance_benefit_year_start_day": {"2026": 165, "2027": -201}}
both = [2026, 2027]


def beside(first, second):
    def one(values):
        return dated(values, both)
    return {
        "people": {"a": one(first), "b": one(second)},
        "tax_units": {"ta": {"members": ["a"]}, "tb": {"members": ["b"]}},
        "families": {"fa": {"members": ["a"]}, "fb": {"members": ["b"]}},
        "marital_units": {"ma": {"members": ["a"]}, "mb": {"members": ["b"]}},
        "spm_units": {"sa": {"members": ["a"]}, "sb": {"members": ["b"]}},
        "households": {h: {"members": [m], "state_code": {"2026": "MT", "2027": "MT"}} for h, m in (("ha", "a"), ("hb", "b"))},
    }


mt = ["mt_ui", "mt_ui_benefits_already_paid", "mt_ui_maximum_benefit_amount"]
add("mt claimant alone", 2027, "MT", [{"a": claim}], mt, both)
add("mt claimant alone, last year", 2026, "MT", [{"a": claim}], mt, both)
H.append(("mt beside a stranger without an entry", 2027, beside(claim, {"age": 50}), mt))
H.append(("mt beside a stranger with mt_ui of 2026 entered", 2027, beside(claim, {"age": 50, "mt_ui": {"2026": 3_000}}), mt))
H.append(("mt beside that stranger, with the amount paid entered", 2027, beside({**claim, "mt_ui_benefits_already_paid_reported": {"2027": 9_204}}, {"age": 50, "mt_ui": {"2026": 3_000}}), mt))

# Ohio: a claim filed in the week of December 20, 2026.
oh = ["oh_ui_average_weekly_wage", "oh_ui_monetarily_eligible", "oh_ui_dependents_count", "oh_ui_weekly_benefit_amount", "oh_ui_maximum_benefit_amount", "oh_ui"]
for year in (2026, 2027):
    add("oh 360 a week, 20 weeks", year, "OH", [{"a": {"age": 40, "oh_ui_base_period_wages": 7_200, "oh_ui_qualifying_weeks": 20, "oh_ui_gross_weekly_earnings": 0, "weeks_unemployed": 30}}], oh)
    add("oh 1,400 a week, 26 weeks", year, "OH", [{"a": {"age": 40, "oh_ui_base_period_wages": 36_400, "oh_ui_qualifying_weeks": 26, "oh_ui_gross_weekly_earnings": 0, "weeks_unemployed": 30}}], oh)
    add("oh 1,700 a week, three children", year, "OH", [{"a": {"age": 40, "oh_ui_base_period_wages": 44_200, "oh_ui_qualifying_weeks": 26, "oh_ui_gross_weekly_earnings": 0, "weeks_unemployed": 30}, "x": child(5), "y": child(8), "z": child(10)}], oh)
    add("oh 1,000 a week, neighbor", year, "OH", [{"a": {"age": 40, "oh_ui_base_period_wages": 26_000, "oh_ui_qualifying_weeks": 26, "oh_ui_gross_weekly_earnings": 0, "weeks_unemployed": 30}}], oh)

# Washington: an owner of 64 in King County, tax collected in 2027.
wa = ["wa_pte_combined_disposable_income", "wa_pte_eligible", "wa_pte_tier", "wa_senior_disabled_property_tax_exemption"]
king = {"county": "KING_COUNTY_WA"}


def owner(before, after, tax_before=8_000):
    return [{"a": {"age": {"2026": 64, "2027": 65}, "employment_income": {"2026": before, "2027": after}, "real_estate_taxes": {"2026": tax_before, "2027": 8_000}, "assessed_property_value": {"2026": 700_000 if tax_before else 0, "2027": 700_000}}}]


add("wa 150,000 in 2026, 30,000 in 2027", 2027, "WA", owner(150_000, 30_000), wa, both, household=king)
add("wa 30,000 in 2026, 150,000 in 2027", 2027, "WA", owner(30_000, 150_000), wa, both, household=king)
add("wa 30,000 in both years, neighbor", 2027, "WA", owner(30_000, 30_000), wa, both, household=king)
add("wa 150,000 in both years, neighbor", 2027, "WA", owner(150_000, 150_000), wa, both, household=king)
add("wa 30,000 in both years, bought in 2027", 2027, "WA", owner(30_000, 30_000, 0), wa, both, household=king)

# SNAP: a citizen of 24 and a member of 61 with Temporary Protected Status.
snap = ["snap", "snap_counted_housing_cost", "snap_excess_medical_expense_deduction", "snap_excess_shelter_expense_deduction", "snap_unit_size"]
for state in ("KS", "TX"):
    for rent in (700, 1_460):
        for status in ("TPS", "CITIZEN"):
            older = {"age": 61, "employment_income": 9_600, "other_medical_expenses": 4_980, "rent": rent * 12, "immigration_status": status}
            add(f"snap {state} rent {rent}, member of 61 {status}", 2026, state, [{"a": {"age": 24, "employment_income": 15_000, "weekly_hours_worked_before_lsr": 40, "immigration_status": "CITIZEN"}}, {"b": older}], snap, unit={"tanf": 0})
    add(f"snap {state} rent 1460, no medical costs", 2026, state, [{"a": {"age": 24, "employment_income": 15_000, "weekly_hours_worked_before_lsr": 40, "immigration_status": "CITIZEN"}}, {"b": {"age": 61, "employment_income": 9_600, "rent": 17_520, "immigration_status": "TPS"}}], snap, unit={"tanf": 0})

    for deduction in (190, 172.5):
        add(f"snap {state} rent 1460, member of 61 TPS, medical deduction of {deduction} entered", 2026, state, [{"a": {"age": 24, "employment_income": 15_000, "weekly_hours_worked_before_lsr": 40, "immigration_status": "CITIZEN"}}, {"b": {"age": 61, "employment_income": 9_600, "other_medical_expenses": 4_980, "rent": 17_520, "immigration_status": "TPS"}}], snap, unit={"tanf": 0, "snap_excess_medical_expense_deduction": {f"2026-{m:02d}": deduction for m in range(1, 13)}})

# HUD: a parent and a child in Washington.
hud = ["wa_sfa", "tanf", "hud_annual_income", "hud_adjusted_income", "hud_ttp", "hud_minimum_rent", "housing_assistance", "snap"]
for name, status in (("five-year bar", {"immigration_status": "LEGAL_PERMANENT_RESIDENT", "years_since_us_entry": 2}), ("citizens, neighbor", {"immigration_status": "CITIZEN"})):
    add(f"hud wa family of two, {name}", 2026, "WA", [{"a": {"age": 30, "rent": 24_000, **status}, "x": child(6, **status)}], hud, unit={"receives_housing_assistance": True}, household={"county": "KING_COUNTY_WA"})

lpr = {"immigration_status": "LEGAL_PERMANENT_RESIDENT", "years_since_us_entry": 2}
add("hud wa family of two, five-year bar, 6,840 of unearned income entered", 2026, "WA", [{"a": {"age": 30, "rent": 24_000, **lpr}, "x": child(6, **lpr)}], hud, unit={"receives_housing_assistance": True, "hud_countable_unearned_income": 6_840}, household={"county": "KING_COUNTY_WA"})
add("hud wa refugee alone", 2026, "WA", [{"a": {"age": 30, "rent": 18_000, "immigration_status": "REFUGEE", "years_since_us_entry": 0}}], ["wa_rca", *hud], unit={"receives_housing_assistance": True}, household={"county": "KING_COUNTY_WA"})

# Texas energy assistance.
tx = ["tx_ceap_eligible", "tx_ceap", "snap", "tx_ceap_countable_income", "spm_unit_fpg"]
year_of = lambda *months: {f"2026-{m:02d}": m in months for m in range(1, 13)}
for wages in (44_000, 57_600):
    for name, report in (("January to June", year_of(*range(1, 7))), ("July to December", year_of(*range(7, 13))), ("all year, neighbor", year_of(*range(1, 13))), ("never, neighbor", year_of())):
        add(f"tx {wages}, SNAP {name}", 2026, "TX", [{"a": {"age": 35, "employment_income": wages, "weekly_hours_worked_before_lsr": 40}, "x": child(4), "y": child(11)}], tx, unit={"electricity_expense": 720, "receives_snap": report})

# Utah.
ut = ["ut_ctc", "ut_ctc_potential", "ut_income_tax", "ut_non_refundable_credits", "state_ctc", "household_net_income"]
for year in (2022, 2023, 2024):
    add("ut parent with 40,000 and a child of 2", year, "UT", [{"a": {"age": 35, "employment_income": 40_000}, "x": child(2)}], ut)
    add("ut parent with 40,000 and a child of 12, neighbor", year, "UT", [{"a": {"age": 35, "employment_income": 40_000}, "x": child(12)}], ut)

# Puerto Rico.
add("pr unrelated dependent of 10", 2024, "PR", [{"a": {"age": 40, "employment_income": 40_000}, "x": child(10, is_related_to_head_or_spouse=False)}], ["pr_refundable_ctc", "ctc", "refundable_ctc"])
add("pr own child of 10", 2024, "PR", [{"a": {"age": 40, "employment_income": 40_000}, "x": child(10)}], ["pr_refundable_ctc", "ctc", "refundable_ctc"])

# California: two registered domestic partners with their children.
ca = ["filing_status", "ca_federal_cdcc", "ca_federal_capped_cdcc", "ca_cdcc", "ca_income_tax", "adjusted_gross_income"]
kids = {"x": child(3, pre_subsidy_childcare_expenses=3_000), "y": child(5, pre_subsidy_childcare_expenses=3_000)}
for name, tax in (("single federal returns", None), ("the parent's federal return is separate, neighbor", {0: {"filing_status": "SEPARATE"}})):
    add(f"ca partners, {name}", 2025, "CA", [{"a": {"age": 35, "employment_income": 99_000, "weekly_hours_worked_before_lsr": 40}, **kids}, {"b": {"age": 35, "employment_income": 40_000, "weekly_hours_worked_before_lsr": 40}}], ca, tax=tax)

# An employer's plan.
esi = ["aca_magi", "offered_aca_disqualifying_esi", "is_aca_ptc_eligible", "aca_ptc", "slcsp"]
for year in (2027, 2028, 2029):
    for share in (0.102, 0.103, 0.11):
        add(f"esi contribution of {share:.1%} of 40,000", year, "TX", [{"a": {"age": 60, "employment_income": 40_000, "offered_esi": True, "esi_self_only_required_contribution": round(40_000 * share, 2)}}], esi, household={"county": "HARRIS_COUNTY_TX"})

system = CountryTaxBenefitSystem()
for year in range(2026, 2032):
    p = system.parameters(f"{year}-01-01").gov.aca
    print(year, "esi_affordability_percentage", p.esi_affordability_percentage, "required_contribution_percentage.final", list(p.required_contribution_percentage.final))

for name, year, situation, variables in H:
    try:
        sim = Simulation(situation=situation)
    except Exception as error:
        print(f"\n## {name} | {year}\n  FAILED {type(error).__name__} {str(error)[:300]}", flush=True)
        continue
    print(f"\n## {name} | {year}", flush=True)
    for variable in variables:
        try:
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
                values = sim.calculate(variable, str(year))
                print(f"  {variable}: {[v if isinstance(v, str) else round(float(v), 2) for v in (values.decode_to_str() if hasattr(values, 'decode_to_str') else values)]}")
        except Exception as error:
            print(f"  {variable}: FAILED {type(error).__name__} {str(error)[:300]}", flush=True)
print("\ndone")
