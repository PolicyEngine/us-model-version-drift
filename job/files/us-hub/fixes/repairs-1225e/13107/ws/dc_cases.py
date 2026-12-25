"""District of Columbia cases: the work rule and adults after September 2027."""
from policyengine_us import Simulation

ROWS = [(2027, 30, 0), (2027, 30, 80), (2028, 30, 0), (2028, 30, 80), (2027, 20, 0), (2027, 20, 80), (2028, 20, 0), (2028, 20, 80), (2028, 21, 80)]
for year, age, hours in ROWS:
    situation = {
        "people": {"p": {k: {year: v} for k, v in {
            "age": age, "immigration_status": "UNDOCUMENTED", "receives_medicaid": True,
            "has_emergency_medical_condition": True, "medicaid_community_engagement_activity_hours": hours}.items()}},
        "tax_units": {"t": {"members": ["p"]}}, "spm_units": {"s": {"members": ["p"]}},
        "marital_units": {"m": {"members": ["p"]}}, "families": {"f": {"members": ["p"]}},
        "households": {"h": {"members": ["p"], "state_code": {year: "DC"}}},
    }
    sim = Simulation(situation=situation)
    names = ["is_medicaid_eligible", "is_medicaid_ineligible_due_to_work_requirement", "is_emergency_medicaid_eligible"]
    print("ROW", year, "age", age, "hours", hours, "| category", sim.calculate("medicaid_category", year, decode_enums=True)[0], "|",
          " | ".join(f"{n} {bool(sim.calculate(n, year)[0])}" for n in names), flush=True)
