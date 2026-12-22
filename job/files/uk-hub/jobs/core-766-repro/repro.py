import sys, policyengine_core, importlib.metadata as m
from policyengine_uk import Simulation
path = policyengine_core.__file__
YEARS = "2026-01-01.2100-12-31"
def person(**k): return {"people": {"a": {"age": {2026: 40}, **{n: {2026: v} for n, v in k.items()}}}}
CASES = [
 ("A stamp duty, nil-rate band abolished", "gov.hmrc.stamp_duty.residential.purchase.main.subsequent[1].threshold", 0,
  {"people": {"a": {"age": {2026: 40}}}, "households": {"h": {"members": ["a"], "region": {2026: "LONDON"},
   "main_residential_property_purchased": {2026: 300_000}, "main_residential_property_purchased_is_first_home": {2026: False}}}},
  "stamp_duty_land_tax", 2026),
 ("B personal allowance 0, all years", "gov.hmrc.income_tax.allowances.personal_allowance.amount", 0, person(employment_income=60_000), "income_tax", 2026),
 ("C basic rate limit 0", "gov.hmrc.income_tax.rates.uk[1].threshold", 0, person(employment_income=50_000), "income_tax", 2026),
]
print(path)
for name, par, val, sit, var, y in CASES:
    out = []
    for ref in (None, {par: {YEARS: val}}):
        try: out.append(round(float(Simulation(situation=sit, reform=ref).calculate(var, y).sum()), 2))
        except Exception as e: out.append(f"{type(e).__name__}: {e}"[:230])
    print(name, "|", par, "|", var, "| current law", out[0], "| reform", out[1], flush=True)
