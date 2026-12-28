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
ok = ["ok_ssp", "ssi", "ok_ssp_countable_income", "ok_ssp_own_countable_income"]
outside = ok + ["ok_tanf_income_from_outside_case", "ok_tanf"]
child = {"age": 9, "is_tax_unit_dependent": True, "ssi_receives_public_income_maintenance": True}
for year, pension in ((2026, 1020), (2027, 1073)):
    for wages, note in ((1076, "all wages"), (996, "wages less the $80"), (900, "nothing counted for the grant")):
        add(f"Oklahoma, pension {pension}, {note} {wages}", year, "OK", {"a": {"age": 70, "taxable_private_pension_income": 12 * pension}, "b": {"age": 45, "employment_income": 12 * wages}, "c": dict(child)}, ok, two)
add("Oklahoma, pension 1020, wages 1076, stepparent entered as outside the case", 2026, "OK", {"a": {"age": 70, "taxable_private_pension_income": 12240}, "b": {"age": 45, "employment_income": 12912, "ok_tanf_adult_outside_case": (EACH, True)}, "c": dict(child)}, outside, two)

partb = ["medicare_part_b_premium", "is_working_disabled_buy_in_for_medicaid", "medicaid_enrolled", "medicaid_category", "msp_part_b_premium_coverage", "medicare_part_b_enrolled", "ssi"]
job = dict(age=52, is_disabled=True, meets_ssi_disability_criteria=True, months_receiving_social_security_disability=36, medicare_quarters_of_coverage=40, weekly_hours_worked_before_lsr=25, monthly_hours_worked=108)
for state in ("CA", "MS", "IL"):
    add(f"{state} worker with a disability, benefits 1090, wages 1600", 2026, state, {"a": dict(job, social_security_disability=13080, employment_income=19200)}, partb)

il = ["ssi", "il_hbwd_premium", "il_hbwd_eligible", "il_hbwd_countable_earned_income", "il_hbwd_countable_unearned_income", "medicaid_category"]
work = dict(job, age=45)
for benefits, wages in ((500, 1060), (200, 1380), (700, 1100)):
    add(f"Illinois worker, benefits {benefits}, wages {wages}, SSI as computed", 2026, "IL", {"a": dict(work, social_security_disability=12 * benefits, employment_income=12 * wages)}, il)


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
