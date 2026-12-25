"""Made-up households on main and on the change, side by side."""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, "repo")
MAIN = open(os.path.join(HERE, "main-commit.txt")).read().strip()

CHILD = r'''
import json, sys
sys.path[:0] = [sys.argv[1], sys.argv[2]]
import numpy as np
import policyengine_us, policyengine_core
from policyengine_us import Simulation
print("tree", policyengine_us.__file__, "core", policyengine_core.__file__, file=sys.stderr)

def sim(homes, year):
    s = {k: {} for k in ("people", "tax_units", "marital_units", "families", "spm_units", "households")}
    for i, (state, people) in enumerate(homes):
        names = []
        for j, inputs in enumerate(people):
            name = f"p{i}_{j}"
            names.append(name)
            s["people"][name] = {k: {year: v} for k, v in inputs.items()}
        for k in ("tax_units", "families", "spm_units"):
            s[k][f"{k}{i}"] = {"members": names}
        for j, name in enumerate(names):
            s["marital_units"][f"m{i}_{j}"] = {"members": [name]}
        s["households"][f"h{i}"] = {"members": names, "state_code": {year: state}}
    return Simulation(situation=s, spm={"geography_kind": "national"})

ms = dict(age=40, employment_income=245_000, taxable_interest_income=20_000)
CASES = {
 "MS loss total": ([("MS", [dict(ms, capital_gains=-10_000)])], "2026", ["adjusted_gross_income", "net_investment_income", "net_investment_income_tax", "ms_agi"]),
 "MS loss long-term": ([("MS", [dict(ms, long_term_capital_gains=-10_000)])], "2026", ["adjusted_gross_income", "net_investment_income", "net_investment_income_tax", "ms_agi"]),
 "MS gain total": ([("MS", [dict(ms, capital_gains=10_000)])], "2026", ["net_investment_income", "income_tax_main_rates", "capital_gains_tax", "income_tax_before_credits", "net_investment_income_tax"]),
 "MS gain long-term": ([("MS", [dict(ms, long_term_capital_gains=10_000)])], "2026", ["net_investment_income", "income_tax_main_rates", "capital_gains_tax", "income_tax_before_credits", "net_investment_income_tax"]),
 "MS total beside long-term": ([("MS", [dict(ms, capital_gains=-10_000)]), ("MS", [dict(ms, long_term_capital_gains=-10_000)])], "2026", ["adjusted_gross_income", "net_investment_income", "net_investment_income_tax", "ms_agi"]),
 "MI gain total": ([("MI", [dict(age=35, employment_income=18_000, capital_gains=13_000), dict(age=7)])], "2026", ["mi_household_resources", "mi_income_tax", "eitc"]),
 "WI loss total": ([("WI", [dict(age=40, capital_gains=-10_000)])], "2026", ["wi_homestead_disqualified_losses"]),
 "OR loss total": ([("OR", [dict(age=40, capital_gains=-10_000)])], "2026", ["or_retirement_credit_disallowed_losses"]),
 "MN gain total": ([("MN", [dict(age=50, capital_gains=1_500_000)])], "2026", ["net_investment_income", "mn_niit"]),
 "OR kids": ([("OR", [dict(age=30, employment_income=49_000, self_employment_income=-19_000, capital_gains=-10_000), dict(age=3)])], "2026", ["adjusted_gross_income", "or_agi", "or_ctc_qualifying_income", "or_ctc"]),
 "IL senior": ([("IL", [dict(age=70, taxable_pension_income=75_500, capital_gains=-5_000, long_term_capital_loss_carryover=4_000)])], "2025", ["adjusted_gross_income", "il_scretd_household_income", "il_scretd_income_eligible"]),
 "AL loss total": ([("AL", [dict(ms, capital_gains=-10_000)])], "2026", ["net_investment_income_tax", "al_federal_income_tax_deduction", "al_income_tax"]),
 "two Texans": ([("TX", [dict(age=40, employment_income=40_000, capital_gains=-10_000)]), ("TX", [dict(age=40, employment_income=250_000, long_term_capital_gains=50_000)])], "2026", ["marginal_tax_rate_on_capital_gains", "net_investment_income"]),
 "second Texan alone": ([("TX", [dict(age=40, employment_income=250_000, long_term_capital_gains=50_000)])], "2026", ["marginal_tax_rate_on_capital_gains"]),
 "Texan, 250,000 wages, loss total": ([("TX", [dict(age=40, employment_income=250_000, capital_gains=-10_000)])], "2026", ["marginal_tax_rate_on_capital_gains"]),
}
out = {}
for name, (homes, year, variables) in CASES.items():
    s = sim(homes, year)
    out[name] = {v: np.round(np.asarray(s.calculate(v, int(year))).astype(float), 4).tolist() for v in variables}
print(json.dumps(out))
'''


def git(*command):
    subprocess.run(["git", "-C", REPO, *command], check=True)


core = sys.path[0]
other = "/tmp/main-tree"
git("worktree", "add", "-q", "--detach", other, MAIN)
results = {}
for label, tree in (("main", other), ("change", REPO)):
    done = subprocess.run([sys.executable, "-c", CHILD, core, tree], capture_output=True, text=True, cwd="/tmp")
    print(done.stderr[-1500:])
    if done.returncode:
        sys.exit(done.returncode)
    results[label] = json.loads(done.stdout.strip().splitlines()[-1])
print("main is", MAIN)
for name, values in results["main"].items():
    for variable, before in values.items():
        after = results["change"][name][variable]
        print(f"{name} | {variable} | {before} | {after} | {'same' if before == after else 'MOVES'}")
