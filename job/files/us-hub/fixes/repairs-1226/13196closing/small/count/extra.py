"""A few households of the description, other programs included. Prints main's and the new commit's amounts."""
import sys

core, tree, label = sys.argv[1:4]
sys.path[:0] = [core, tree]
from policyengine_us import Simulation  # noqa: E402


def run(name, people, year, unit, wants, period=None):
    members = list(people)
    sim = Simulation(situation={"people": people, "spm_units": {"u": {"members": members, **unit}}, "tax_units": {"t": {"members": members}},
                                "households": {"h": {"members": members, "state_code": {year: "DE"}}}})
    got = {}
    for v in wants:
        got[v] = round(float(sim.calculate(v, period or year).sum()), 2)
    print("EXTRA", label, "|", name, "|", got, flush=True)


y = lambda v, year: {year: v}
for year in (2026, 2027):
    base = {"p": {"age": y(40, year)}, "c": {"age": y(10, year)}, "g": {"age": y(18, year)}}
    run(f"children of 10 and 18, no income, {year}", base, year, {}, ("de_tanf", "snap"))
wages = {f"2027-{m:02d}": (90 if m in (1, 5) else 2151 if m < 10 else 3000) for m in range(1, 13)}
enrolled = {f"2027-{m:02d}": m in (1, 5) for m in range(1, 13)}
run("wages of 90, 2151 and 3000 in 2027, child of 18 out",
    {"p": {"age": y(40, 2027), "employment_income_before_lsr": y(sum(wages.values()), 2027), "tanf_gross_earned_income": wages, "de_tanf_earned_income_disregard_month": {"2027-01": 4}},
     "c": {"age": y(10, 2027)}, "g": {"age": y(18, 2027)}}, 2027, {"is_tanf_enrolled": enrolled}, ("de_tanf", "snap"))
for year, w in ((2024, 2287), (2026, 2287)):
    run(f"grant below 10 and a schoolchild, {year}",
        {"p": {"age": y(38, year), "employment_income_before_lsr": y(12 * w, year)}, "c": {"age": y(8, year), "is_in_k12_school": y(True, year)}}, year,
        {"childcare_expenses": y(2100, year), "is_tanf_enrolled": {f"{year}-{m:02d}": True for m in range(1, 13)}, "takes_up_snap_if_eligible": y(False, year)},
        ("de_tanf", "free_school_meals", "reduced_price_school_meals", "school_meal_daily_subsidy"))
