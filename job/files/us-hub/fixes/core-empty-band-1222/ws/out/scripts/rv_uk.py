"""Made-up UK households with the basic rate limit at 37,700, at one penny and at 0."""
import numpy as np, policyengine_core
from policyengine_uk import Simulation
print(policyengine_core.__file__, flush=True)
Y = 2026
people = {
 "pay": dict(employment_income=50_000),
 "savings": dict(savings_interest_income=60_000),
 "dividends": dict(dividend_income=60_000),
 "gains": dict(employment_income=30_000, capital_gains=50_000),
 "gift_aid": dict(employment_income=50_000, gift_aid_grossed_up=2_000),
 "earner": dict(employment_income=40_000), "spouse": dict(employment_income=0),
}
sit = {"people": {n: {"age": {Y: 40}, **{k: {Y: v} for k, v in d.items()}} for n, d in people.items()}, "benunits": {}, "households": {}}
for n in people:
    if n == "spouse": continue
    m = [n, "spouse"] if n == "earner" else [n]
    sit["benunits"]["b_" + n] = {"members": m, **({"is_married": {Y: True}} if n == "earner" else {})}
    sit["households"]["h_" + n] = {"members": m, "region": {Y: "LONDON"}}
R = "gov.hmrc.income_tax.rates.uk[1].threshold"; T = f"{Y-1}-01-01.2100-12-31"
VARS = ["income_tax", "earned_income_tax", "savings_income_tax", "dividend_income_tax", "capital_gains_tax", "savings_allowance", "marriage_allowance", "basic_rate_savings_income", "higher_rate_savings_income", "higher_rate_earned_income"]
res = {}
for lab, v in (("37,700", None), ("0.01", 0.01), ("0", 0)):
    try:
        sim = Simulation(situation=sit, reform=None if v is None else {R: {T: v}})
        print(lab, "thresholds", sim.tax_benefit_system.parameters("2026-06-01").gov.hmrc.income_tax.rates.uk.thresholds, flush=True)
    except Exception as e: print(lab, type(e).__name__, str(e)[:300]); continue
    for var in VARS:
        try: res[lab, var] = np.round(np.asarray(sim.calculate(var, Y), dtype=float), 2)
        except Exception as e: res[lab, var] = f"{type(e).__name__}: {str(e)[:200]}"
print("people", list(people))
for var in VARS:
    for lab in ("37,700", "0.01", "0"): print(f"{var:28s} limit {lab:>7s}", res.get((lab, var)))
