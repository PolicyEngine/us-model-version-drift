from policyengine_us import Simulation

NAMES = ["or_erdc", "childcare_expenses", "income_tax", "or_income_tax", "snap", "wic", "free_school_meals", "reduced_price_school_meals", "household_net_income"]


def run(year, wage, hours, age, expenses, child=None, parent=None):
    months = [f"{year}-{m:02d}" for m in range(1, 13)]
    monthly = lambda d: {k: {m: v for m in months} for k, v in (d or {}).items()}
    s = Simulation(situation={
        "people": {"parent": {"age": {year: 30}, "employment_income": {year: wage}, "weekly_hours_worked_before_lsr": {year: hours}, **monthly(parent)},
                   "child": {"age": {year: age}, "pre_subsidy_childcare_expenses": {year: expenses}, "or_erdc_provider_area": {m: "AREA_A" for m in months},
                             "or_erdc_provider_type": {m: "CERTIFIED_CENTER" for m in months}, **monthly(child)}},
        "households": {"home": {"members": ["parent", "child"], "state_code": {year: "OR"}}}})
    return {n: round(float(s.calculate(n, year, map_to="household").sum()), 2) for n in NAMES}


for title, args in {"2026, $24,000, child of 4, $14,000 a year": (2026, 24_000, 40, 4, 14_000), "2024, $30,000, child of 6, $9,000 a year": (2024, 30_000, 40, 6, 9_000)}.items():
    print(title)
    cases = {"no new input": {}, "43 hours billed": {"child": {"or_erdc_monthly_billed_hours": 43}},
             "$600 a month entered": {"child": {"or_erdc_monthly_billed_charge": 600}},
             "minimum wage entered": {"parent": {"or_erdc_applicable_minimum_wage": 15.55}}}
    for name, more in cases.items():
        print(f"  {name:22}", run(*args, **more), flush=True)
print("2026, $24,000, child of 4, no yearly expenses")
for name, more in {"no new input": {}, "$600 a month entered": {"child": {"or_erdc_monthly_billed_charge": 600}}}.items():
    print(f"  {name:22}", run(2026, 24_000, 40, 4, 0, **more), flush=True)
