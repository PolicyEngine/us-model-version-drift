"""Repealing an above-the-line deduction should give what a household without it gets.

For each listed deduction: A = a reform that takes it off gov.irs.ald.deductions; B = the same reform with the amount itself set to zero.
Any variable that differs still reads the repealed amount. Prints them by state, for one rich household in each state and DC."""
import json, os, sys, time
import numpy as np
from policyengine_us import Simulation
from policyengine_us.system import system
from policyengine_core.reforms import Reform
YEAR = 2026
KIND = os.environ["KIND"]
OUT = f"/w/us-hub/fixes/scale-test-1223/ws/out/oracle-{KIND}.json"
LIST = list(system.parameters(f"{YEAR}-01-01").gov.irs.ald.deductions)
STATES = [s.name for s in system.variables["state_code"].possible_values]
STATES = [s for s in STATES if len(s) == 2 and s not in ("PR", "GU", "VI", "MP", "AS", "UM", "AA", "AE", "AP", "FM", "MH", "PW", "UK")]
print(len(STATES), "states;", len(LIST), "deductions", flush=True)
V = system.variables
def known(d): return {k: v for k, v in d.items() if k in V or print("no variable", k)}
HEAD = known(dict(age=66, employment_income=22_000, self_employment_income=30_000, self_employed_health_insurance_premiums=3_000, self_employed_pension_contributions=4_000, educator_expense=250, student_loan_interest=900, alimony_expense=3_600, divorce_year=2010, health_savings_account_ald_person=1_500, early_withdrawal_penalty=120, traditional_ira_contributions=2_000, us_bonds_for_higher_ed=700, qualified_adoption_assistance_expense=800, social_security_retirement=9_000, taxable_interest_income=600, tax_exempt_interest_income=300, rent=9_000, real_estate_taxes=2_400))
SPOUSE = known(dict(age=50, employment_income=6_000, self_employment_income=4_000, educator_expense=100, health_savings_account_ald_person=300, traditional_ira_contributions=500, early_withdrawal_penalty=30))
KID = known(dict(age=8, is_tax_unit_dependent=True)); TEEN = known(dict(age=17, is_tax_unit_dependent=True, employment_income=2_000, early_withdrawal_penalty=20))
TAX = known(dict(specified_possession_income=500, puerto_rico_income=400, health_savings_account_ald=1_800))
def situation(kind):
    s = {k: {} for k in ("people", "tax_units", "spm_units", "families", "marital_units", "households")}
    for st in STATES:
        who = {"joint": [HEAD, SPOUSE, KID, TEEN], "head": [HEAD, KID, TEEN], "low": [dict(HEAD, employment_income=3_000, self_employment_income=9_000, self_employed_pension_contributions=500), KID]}[kind]
        names = [f"{st}{i}" for i in range(len(who))]
        for n, p in zip(names, who): s["people"][n] = {k: {YEAR: v} for k, v in p.items()}
        adults = 2 if kind == "joint" else 1
        for e in ("tax_units", "spm_units", "families", "households"): s[e][st] = {"members": names}
        s["tax_units"][st].update({k: {YEAR: v} for k, v in TAX.items()})
        s["households"][st]["state_code"] = {YEAR: st}
        s["marital_units"][st] = {"members": names[:adults]}
        for n in names[adults:]: s["marital_units"][n] = {"members": [n]}
    return s
def repeal(name):
    class repealed(Reform):
        def apply(self):
            def edit(parameters):
                p = parameters.gov.irs.ald.deductions
                p.update(start=__import__("policyengine_core.periods", fromlist=["instant"]).instant(f"{YEAR}-01-01"), value=[d for d in p(f"{YEAR}-01-01") if d != name])
                return parameters
            self.modify_parameters(edit)
    return repealed
OUTPUTS = ["household_net_income", "income_tax", "state_income_tax", "household_benefits"]
def run(sit, name, zero):
    sim = Simulation(situation=sit, reform=repeal(name))
    if zero:
        for v in (name, f"{name}_person"):
            if v in V: sim.set_input(v, YEAR, np.zeros(sim.get_variable_population(v).count, dtype=np.float32))
    for o in OUTPUTS: sim.calculate(o, YEAR)
    for v in EXTRA:
        try: sim.calculate(v, YEAR)
        except Exception as e: FAILED.setdefault(v, repr(e)[:80])
    return sim
EXTRA = sorted(v for v in V if v.endswith(("_agi", "_magi")) or v.startswith(("agi_plus", "medicaid_magi", "aca_magi")) if V[v].definition_period == "year")
FAILED = {}; found = {}
for kind in (KIND,):
    sit = situation(kind)
    for name in LIST:
        t = time.time(); a, b = run(sit, name, False), run(sit, name, True); hits = {}
        for v in sorted(V):
            if v in (name, f"{name}_person"): continue
            for period in a.get_holder(v).get_known_periods():
                x, y = a.get_holder(v).get_array(period), b.get_holder(v).get_array(period)
                if x is None or y is None or x.dtype.kind not in "fiub": continue
                bad = np.abs(np.asarray(x, float) - np.asarray(y, float)) > 0.011
                if bad.any():
                    pop = a.get_variable_population(v); hh = pop.household("state_code", YEAR) if pop.entity.key != "household" else pop("state_code", YEAR)
                    states = sorted({str(c) for c in np.asarray(hh.decode_to_str() if hasattr(hh, "decode_to_str") else hh)[bad]})
                    hits[v] = sorted(set(hits.get(v, [])) | set(states))
        found.setdefault(name, {})[kind] = hits
        print(f"== {kind} {name}: {len(hits)} variables differ ({time.time()-t:.0f}s)", flush=True)
        for v, st in hits.items(): print("   ", v, "ALL" if len(st) > 45 else ",".join(st), flush=True)
        json.dump(found, open(OUT, "w"))
print("could not calculate", FAILED); print("ORACLE DONE")
