"""Every row of the description's new table, plus the tuition example, on whichever version is loaded."""
import json
import os
from policyengine_us import Simulation, CountryTaxBenefitSystem

SYSTEM = CountryTaxBenefitSystem()
AGREE, ALLYEAR = "is_claimed_under_multiple_support_agreement", "lived_with_tax_filer_all_year"
PAY, COST, TUITION = "care_and_support_payments_from_tax_filer", "care_and_support_costs", "qualified_tuition_expenses"
YEARS = [2024, 2025, 2026]
NEW = AGREE in SYSTEM.variables


def every(v):
    return {y: v for y in YEARS}


def run(name, other, extra=None):
    """other: the second person's inputs by year. extra: a second household's second person."""
    people, tax_units, homes = {}, {}, {}
    for k, o in enumerate([other] + ([extra] if extra else []), 1):
        people[f"filer{k}"] = {"age": every(45), "is_tax_unit_head": every(True), "employment_income": every(62_000)}
        o = {a: b for a, b in o.items() if a in SYSTEM.variables}
        people[f"other{k}"] = {"is_tax_unit_dependent": every(True), **o}
        tax_units[f"unit{k}"] = {"members": [f"filer{k}", f"other{k}"]}
        homes[f"home{k}"] = {"members": [f"filer{k}", f"other{k}"], "state_code": every("NY")}
    s = Simulation(situation={"people": people, "tax_units": tax_units, "households": homes})
    row = {}
    for y in (2024, 2026):
        row[y] = {"status": str(s.calculate("filing_status", y).decode_to_str()[0]), "std": float(s.calculate("standard_deduction", y)[0]),
                  "ny": float(s.calculate("ny_exemptions", y)[0]), "tax": round(float(s.calculate("income_tax_before_credits", y)[0]), 2),
                  "tuition": round(float(s.calculate(TUITION, y)[1]), 2), "estimate": round(float(s.calculate("estimated_care_and_support_costs", y)[1]), 2)}
    print(name, json.dumps(row), flush=True)
    return row


PARENT = {"age": every(71), "is_parent_of_filer_or_spouse": every(True)}
FRIEND = {"age": every(71), "is_related_to_head_or_spouse": every(False)}
STUDENT = {"age": every(30), "is_full_time_student": every(True)}
under = {PAY: {2024: 4_000, 2026: 6_000}, COST: {2024: 10_000, 2026: 10_000}}
paid = {PAY: {2026: 6_000}, COST: {2026: 10_000}}
out = {"new version": NEW}
R = {
    "1 agreement 2024, 60% in 2026": ({**PARENT, **under, AGREE: {2024: True}}, None),
    "2 same, agreement false for 2026": ({**PARENT, **under, AGREE: {2024: True, 2026: False}}, None),
    "3 not all year 2024, 60% in 2026": ({**FRIEND, **paid, ALLYEAR: {2024: False}}, None),
    "4 same, all year true for 2026": ({**FRIEND, **paid, ALLYEAR: {2024: False, 2026: True}}, None),
    "5 agreement and 40% for 2024 only": ({**PARENT, PAY: {2024: 4_000}, COST: {2024: 10_000}, AGREE: {2024: True}}, None),
    "6 same, another family's agreement for 2026": ({**PARENT, PAY: {2024: 4_000}, COST: {2024: 10_000}, AGREE: {2024: True}}, {**PARENT, AGREE: {2026: True}}),
    "7 row 1, another family's agreement for 2026": ({**PARENT, **under, AGREE: {2024: True}}, {**PARENT, AGREE: {2026: True}}),
    "8 row 3, another family's residence for 2026": ({**FRIEND, **paid, ALLYEAR: {2024: False}}, {**FRIEND, ALLYEAR: {2026: True}}),
    "9 student, tuition 2024, 8,500 paid 2026": ({**STUDENT, TUITION: {2024: 4_000}, PAY: {2026: 8_500}}, None),
    "10 same, another student's tuition for 2026": ({**STUDENT, TUITION: {2024: 4_000}, PAY: {2026: 8_500}}, {**STUDENT, TUITION: {2026: 4_000}}),
    "11 student, tuition entered for 2026": ({**STUDENT, TUITION: {2024: 4_000, 2026: 4_000}, PAY: {2026: 8_500}}, {**STUDENT, TUITION: {2026: 4_000}}),
}
for name, (other, extra) in R.items():
    out[name] = run(name, other, extra)
os.makedirs("out", exist_ok=True)
json.dump(out, open("out/rows.json", "w"), indent=1)
print("NEW" if NEW else "MAIN", "DONE")
