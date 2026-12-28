"""On a GitHub runner: fetch one commit of policyengine-us and print the cash aid of a few made-up homes, each in a simulation of its own."""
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
YEAR = 2026
H = []


def add(name, state, people, variables, unit=None, county=None, returns=None, couples=()):
    """returns: the members of each tax return; couples: married pairs. Values hold for all of 2026."""
    names = list(people)
    returns = returns or [names]
    single = [[n] for n in names if not any(n in c for c in couples)]
    months = lambda v: {f"{YEAR}-{m:02d}": v for m in range(1, 13)}
    H.append((name, {
        "people": {n: {k: {str(YEAR): v} for k, v in p.items()} for n, p in people.items()},
        "tax_units": {f"t{i}": {"members": m} for i, m in enumerate(returns)},
        "marital_units": {f"m{i}": {"members": list(m)} for i, m in enumerate([*couples, *single])},
        "families": {"f": {"members": names}},
        "spm_units": {"s": {"members": names, **{k: months(v) for k, v in (unit or {}).items()}}},
        "households": {"h": {"members": names, "state_code": {str(YEAR): state}, **({"county": {str(YEAR): county}} if county else {})}},
    }, variables))


adult = lambda age=30, **more: {"age": age, **more}
kid = lambda age=8, **more: {"age": age, "is_tax_unit_dependent": True, **more}

ct = ["ct_tfa", "ct_tfa_payment_standard", "tanf_fpg"]
for wages in (0, 21_000, 30_000, 45_000, 50_000):
    add(f"CT enrolled, wages {wages}", "CT", {"p": adult(employment_income=wages), "c": kid()}, ct, {"is_tanf_enrolled": True})

wy = ["wy_power", "wy_power_payment_standard", "wy_power_countable_income"]
add("WY mother, child 5, partner with 12000", "WY", {"p": adult(), "c": kid(5), "x": adult(32, employment_income=12_000)}, wy, returns=[["p", "c"], ["x"]])
add("WY mother and child 5 alone", "WY", {"p": adult(), "c": kid(5)}, wy)

tn = ["tn_ff", "tn_ff_countable_income", "tn_ff_payment_standard"]
add("TN mother, child 8, husband with 22800", "TN", {"p": adult(), "s": adult(32, employment_income=22_800), "c": kid()}, tn, couples=[("p", "s")])
add("TN mother, child 8, unmarried partner with 22800", "TN", {"p": adult(), "c": kid(), "s": adult(32, employment_income=22_800)}, tn, returns=[["p", "c"], ["s"]])
add("TN mother and child 8 alone", "TN", {"p": adult(), "c": kid()}, tn)
add("TN mother and child 8, unearned 774 a month", "TN", {"p": adult(interest_income=9_288), "c": kid()}, tn)

al = ["al_tanf", "al_tanf_countable_income", "al_tanf_payment_standard"]
student = dict(is_full_time_student=True, is_in_secondary_school=True)
add("AL parent, student 16 with 3600", "AL", {"p": adult(40), "c": kid(16, employment_income=3_600, **student)}, al)
add("AL parent, student 16 without wages", "AL", {"p": adult(40), "c": kid(16, **student)}, al)
add("AL parent with 4800, child 8", "AL", {"p": adult(employment_income=4_800), "c": kid()}, al)

ca = ["ca_tanf", "ca_tanf_countable_income_recipient", "ca_tanf_maximum_payment"]
la = "LOS_ANGELES_COUNTY_CA"
add("CA wages 12000, no support", "CA", {"p": adult(employment_income=12_000), "c": kid()}, ca, county=la)
add("CA wages 12000, support 3600 on parent", "CA", {"p": adult(employment_income=12_000, child_support_received=3_600), "c": kid()}, ca, county=la)
add("CA wages 12000, support 3600 on child", "CA", {"p": adult(employment_income=12_000), "c": kid(child_support_received=3_600)}, ca, county=la)
add("CA check: 2400 of counted unearned income", "CA", {"p": adult(employment_income=12_000, interest_income=2_400), "c": kid()}, ca, county=la)
add("CA check: 3000 of counted unearned income", "CA", {"p": adult(employment_income=12_000, interest_income=3_000), "c": kid()}, ca, county=la)
add("CA wages 12000, pension 3600", "CA", {"p": adult(52, employment_income=12_000, taxable_private_pension_income=3_600), "c": kid(4)}, ca, county=la)
add("CA check: 3600 of counted unearned income", "CA", {"p": adult(52, employment_income=12_000, interest_income=3_600), "c": kid(4)}, ca, county=la)
add("CA wages 29400, pension 18000", "CA", {"p": adult(52, employment_income=29_400, taxable_private_pension_income=18_000), "c": kid(4)}, ca, county=la)

va = ["va_tanf", "va_tanf_grant_standard", "va_tanf_need_standard", "va_tanf_countable_income"]
for county in ("ARLINGTON_COUNTY_VA", "RICHMOND_CITY_VA"):
    add(f"VA mother, child 5, daughter 19 with 9600, {county}", "VA", {"p": adult(42), "c": kid(5), "d": adult(19, employment_income=9_600)}, va, county=county, returns=[["p", "c"], ["d"]])
    add(f"VA mother and child 5 alone, {county}", "VA", {"p": adult(42), "c": kid(5)}, va, county=county)
extra = {f"u{i}": kid(6 + i, immigration_status="UNDOCUMENTED") for i in range(4)}
add("VA mother with survivor benefits 6000, citizen child 8, four undocumented children", "VA", {"p": adult(35, social_security_survivors=6_000), "c": kid(8), **extra}, va, county="ARLINGTON_COUNTY_VA")
add("VA mother with survivor benefits 6000, citizen child 8", "VA", {"p": adult(35, social_security_survivors=6_000), "c": kid(8)}, va, county="ARLINGTON_COUNTY_VA")

nm = ["nm_works", "nm_works_maximum_benefit", "nm_works_countable_income"]
add("NM parent, child, undocumented second parent", "NM", {"p": adult(), "x": adult(32, immigration_status="UNDOCUMENTED"), "c": kid()}, nm, couples=[("p", "x")])
add("NM parent and child alone", "NM", {"p": adult(), "c": kid()}, nm)

dc = ["dc_tanf", "ssi", "dc_tanf_countable_income", "dc_tanf_standard_payment"]
for benefit in (0, 7_200, 12_096):
    add(f"DC parent on SSI with {benefit} of Social Security, child 8", "DC", {"p": adult(40, is_disabled=True, social_security_disability=benefit), "c": kid()}, dc)

for name, situation, variables in H:
    print(f"\n## {name}", flush=True)
    try:
        sim = Simulation(situation=situation)
        for variable in variables:
            if sim.tax_benefit_system.variables[variable].definition_period == "month":
                rows = [[round(float(v), 2) for v in sim.calculate(variable, f"{YEAR}-{m:02d}")] for m in range(1, 13)]
                runs = []
                for m, row in enumerate(rows, 1):
                    if runs and runs[-1][1] == row:
                        runs[-1][0][1] = m
                    else:
                        runs.append([[m, m], row])
                print(f"  {variable}: year {[round(sum(c), 2) for c in zip(*rows)]}; " + "; ".join(f"months {a}-{b} {row}" for (a, b), row in runs))
            else:
                print(f"  {variable}: {[round(float(v), 2) for v in sim.calculate(variable, str(YEAR))]}")
    except Exception as error:
        print("  ERROR", type(error).__name__, str(error)[:400])
