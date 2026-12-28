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

# 1 Couples of 70, one spouse or both in a personal care home (Georgia: no entry of a state supplement)
def old(ss=0, **more):
    return {"age": 70, "social_security_retirement": 12 * ss, **more}
add("couple: a without income, b $1,988, one household", 2026, "GA", {"a": old(), "b": old(1988)}, ssi, two)
add("the same in Kentucky, a in a personal care home", 2026, "KY", {"a": old(ky_ssp_category=(EACH, "PCH")), "b": old(1988)}, ssi, two)
add("a alone", 2026, "GA", {"a": old()}, ssi)
add("b alone, $1,988", 2026, "GA", {"b": old(1988)}, ssi)
add("couple: $1,500 and $300", 2026, "GA", {"a": old(1500, is_in_residential_care_facility=(EACH, True)), "b": old(300, is_in_residential_care_facility=(EACH, True))}, ssi, two)
add("$1,500 alone", 2026, "GA", {"a": old(1500)}, ssi)
add("$300 alone", 2026, "GA", {"b": old(300)}, ssi)
add("couple: a $1,014, b without income", 2026, "GA", {"a": old(1014), "b": old()}, ssi, two)
add("Pennsylvania couple, a in a personal care home all year", 2026, "PA", {"a": old(pa_ssp_care_home=(EACH, "PERSONAL_CARE")), "b": old(1988)}, ssi + ["pa_ssp_personal_care_separation"], two)

# 2 Oklahoma supplement, child in a TANF grant that counted $80 a month of the spouse's wages
ok = ["ok_ssp", "ssi", "ok_ssp_countable_income"]
for year, pay in ((2026, 3099), (2027, 3205)):
    for wages, note in ((pay, "all wages"), (pay - 80, "wages less the $80")):
        add(f"Oklahoma child in TANF, {note} {wages}", year, "OK", {"a": {"age": 70}, "b": {"age": 45, "employment_income": 12 * wages}, "c": {"age": 9, "is_tax_unit_dependent": True, "ssi_receives_public_income_maintenance": True}}, ok, two)
add("Oklahoma child not in TANF", 2026, "OK", {"a": {"age": 70}, "b": {"age": 45, "employment_income": 12 * 3099}, "c": {"age": 9, "is_tax_unit_dependent": True}}, ok, two)

# 3 Connecticut supplement, couples of 70 who each pay $450 of rent a month
ct = ["ct_ssp", "ct_ssp_person", "ssi", "ct_ssp_need_standard", "ct_ssp_countable_income"]
for x, y in ((1300, 0), (1000, 0), (1200, 0), (650, 650), (0, 0)):
    add(f"Connecticut couple, Social Security {x} and {y}", 2026, "CT", {"a": old(x, rent=5400), "b": old(y, rent=5400)}, ct, two)
add("Connecticut couple, pension 1600 and 0", 2026, "CT", {"a": old(taxable_pension_income=19200, rent=5400), "b": old(rent=5400)}, ct, two)
add("Connecticut single, no income", 2026, "CT", {"a": old(rent=5400)}, ct)

# 4 Indiana residential care
ind = ["in_ssp", "ssi", "ssi_countable_income_monthly", "in_ssp_rcap_eligible"]
lic = dict(in_resides_in_licensed_residential_facility=(EACH, True), bank_account_assets=1000)
add("Indiana resident on SSI", 2026, "IN", {"a": old(**lic)}, ind)
add("Indiana resident, Social Security 1100", 2026, "IN", {"a": old(1100, medicaid_enrolled=True, **lic)}, ind)
add("Indiana, at home on SSI", 2026, "IN", {"a": old(bank_account_assets=1000)}, ind)

# 5 South Carolina care home supplement
sc = ["sc_ssi_state_supplement", "sc_ssi_state_supplement_pna", "ssi"]
for year in (2026, 2027):
    for x in (0, 1300, 1830):
        add(f"South Carolina resident, Social Security {x}", year, "SC", {"a": old(x, is_in_residential_care_facility=(EACH, True))}, sc)
add("South Carolina, at home", 2027, "SC", {"a": old()}, sc)

# 6 SSI wages lower than last year
add("wages of $645 a month in 2025 and $85 in 2026", 2026, "GA", {"a": {"age": {"2025": 70, "2026": 71}, "employment_income": {"2025": 7740, "2026": 1020}}}, ssi)

# 7 Families without a residence
kid = {"age": 10, "is_blind": True, "is_tax_unit_dependent": True}
for flag in (True, False):
    add(f"blind child of 10, parent earns $3,500, homeless {flag}", 2026, "GA", {"p": {"age": 35, "employment_income": 42000}, "c": dict(kid)}, ssi, household={"is_homeless": flag})
    add(f"claimant of 70, spouse of 60 earns $2,000, homeless {flag}", 2026, "GA", {"a": {"age": 70}, "b": {"age": 60, "employment_income": 24000}}, ssi, two, household={"is_homeless": flag})
add("claimant of 70 alone, homeless", 2026, "GA", {"a": {"age": 70}}, ssi, household={"is_homeless": True})

# 8 Part B premium of a worker with a disability
partb = ["medicare_part_b_premium", "is_working_disabled_buy_in_for_medicaid", "medicaid_enrolled", "medicaid_category", "msp_part_b_premium_coverage", "medicare_part_b_enrolled"]
job = dict(age=52, is_disabled=True, meets_ssi_disability_criteria=True, months_receiving_social_security_disability=36, medicare_quarters_of_coverage=40, weekly_hours_worked_before_lsr=30)
for state in ("CA", "MS", "IL"):
    add(f"{state} worker with a disability, benefits 1090, wages 2000", 2026, state, {"a": dict(job, social_security_disability=13080, employment_income=24000)}, partb)
add("CA worker with a disability, benefits 1090, wages 6000", 2026, "CA", {"a": dict(job, social_security_disability=13080, employment_income=72000)}, partb)

# 9 Illinois premium of a worker on SSI
il = ["il_hbwd_premium", "il_hbwd_eligible", "il_hbwd_countable_earned_income", "il_hbwd_countable_unearned_income", "ssi"]
work = dict(age=45, is_disabled=True, meets_ssi_disability_criteria=True, weekly_hours_worked_before_lsr=30)
add("Illinois worker, wages 1800, SSI 486.50 entered", 2026, "IL", {"a": dict(work, employment_income=21600, ssi=(EACH, 486.5))}, il)
add("Illinois worker, wages 1800, disability benefits 486.50, SSI 0", 2026, "IL", {"a": dict(work, employment_income=21600, social_security_disability=5838, ssi=(EACH, 0))}, il)
add("Illinois worker, wages 1800, SSI 0", 2026, "IL", {"a": dict(work, employment_income=21600, ssi=(EACH, 0))}, il)
add("Illinois worker, wages 600, SSI as computed", 2026, "IL", {"a": dict(work, employment_income=7200)}, il + ["medicaid_category", "medicaid_enrolled"])

# 10 Medicaid match
fed = ["medicaid_federal_share", "medicaid_cost", "medicaid_federal_cost", "medicaid_state_cost", "medicaid_category"]
for year in (2015, 2016, 2017, 2018):
    add("Ohio parent, wages 20,000, two children", year, "OH", {"p": {"age": 35, "employment_income": 20000}, "c": {"age": 8, "is_tax_unit_dependent": True}, "d": {"age": 5, "is_tax_unit_dependent": True}}, fed)
add("Texas parent, wages 20,000, two children", 2015, "TX", {"p": {"age": 35, "employment_income": 20000}, "c": {"age": 8, "is_tax_unit_dependent": True}, "d": {"age": 5, "is_tax_unit_dependent": True}}, fed)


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
