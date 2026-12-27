"""Prints how the model reads wages that fall in July: entered for the year, by month, and as SSI wages by month."""
import sys
import numpy as np
from policyengine_us import Simulation

Y = 2027
MONTHS = [f"{Y}-{m:02d}" for m in range(1, 13)]
fall = {m: 3_801 if i < 6 else 1_401 for i, m in enumerate(MONTHS)}


def home(wages, **more):
    return dict(
        people=dict(
            parent=dict(age={Y: 40}, person_id={Y: 1}, child_support_expense={Y: 2_400}, **wages),
            child=dict(age={Y: 10}, person_id={Y: 2}, parent_1_id={Y: 1}, meets_ssi_disability_criteria={Y: True}, child_support_received={Y: 4_320}),
        ),
        tax_units=dict(t=dict(members=["parent", "child"])),
        marital_units=dict(a=dict(members=["parent"]), b=dict(members=["child"])),
        households=dict(h=dict(members=["parent", "child"], state_code={Y: "KS"})),
    )


forms = {
    "wages for the year": dict(employment_income={Y: 31_212}),
    "wages by month": dict(employment_income=dict(fall)),
    "wages before responses by month": dict(employment_income_before_lsr=dict(fall)),
    "SSI wages by month": dict(ssi_earned_income=dict(fall)),
    "wages for the year and SSI wages by month": dict(employment_income={Y: 31_212}, ssi_earned_income=dict(fall)),
    "wages for the year and for each month": dict(employment_income={Y: 31_212, **fall}),
}
for name, wages in forms.items():
    try:
        s = Simulation(situation=home(wages))
        row = [round(float(s.calculate(v, Y)[i]), 2) for v, i in (("employment_income", 0), ("ssi_earned_income", 0), ("ssi_countable_income", 1), ("ssi", 1))]
        by_month = [round(float(s.calculate("ssi_countable_income_monthly", m)[1]), 2) for m in (MONTHS[0], MONTHS[-1])]
        kept = {v: sorted(str(p) for b, p in s.get_holder(v).get_known_branch_periods())[:14] for v in ("employment_income", "employment_income_before_lsr", "ssi_earned_income")}
        keys = sorted({f"{k[0]} {k[2]}" for k in getattr(s, "_user_input_keys", set()) if "earned" in k[0] or "employment" in k[0]})[:16]
        print("FORM", name, "| wages, SSI wages, countable, SSI:", row, "| January, December:", by_month, "| stored:", kept, "| inputs:", keys, flush=True)
    except Exception as e:
        print("FORM", name, "| refused:", type(e).__name__, str(e)[:300].replace("\n", " "), flush=True)
