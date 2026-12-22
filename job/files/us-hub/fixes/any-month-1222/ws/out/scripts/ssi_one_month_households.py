"""Households where one adult reports SSI in some months of 2026."""

from policyengine_us import Simulation

YEAR = 2026
MONTHS = [f"{YEAR}-{m:02d}" for m in range(1, 13)]
PATTERNS = {
    "never": [],
    "all year": MONTHS,
    "June only": ["2026-06"],
    "January to November": MONTHS[:11],
}


def run(state, county, months, kids, earnings, outputs, person=None, household=None):
    adult = {
        "age": {YEAR: 40},
        "employment_income": {YEAR: earnings},
        "ssi": {m: 0 for m in MONTHS},
        "receives_ssi": {m: m in months for m in MONTHS},
    }
    adult.update({k: {YEAR: v} for k, v in (person or {}).items()})
    people = {"adult": adult}
    for i, age in enumerate(kids):
        people[f"child{i}"] = {
            "age": {YEAR: age},
            "ssi": {m: 0 for m in MONTHS},
            "receives_ssi": {m: False for m in MONTHS},
        }
    members = list(people)
    home = {"members": members, "state_code": {YEAR: state}}
    if county:
        home["county_str"] = {YEAR: county}
    home.update({k: {YEAR: v} for k, v in (household or {}).items()})
    sim = Simulation(
        situation={
            "people": people,
            "families": {"f": {"members": members}},
            "spm_units": {"s": {"members": members}},
            "tax_units": {"t": {"members": members}},
            "marital_units": {
                f"m{i}": {"members": [name]} for i, name in enumerate(members)
            },
            "households": {"h": home},
        }
    )
    out = {}
    for name in outputs:
        variable = sim.tax_benefit_system.variables[name]
        if variable.value_type is float and str(variable.definition_period).lower().endswith("month"):
            out[name] = round(sum(float(sim.calculate(name, m).sum()) for m in MONTHS), 2)
        else:
            value = sim.calculate(name, YEAR)
            if variable.value_type is float:
                out[name] = round(float(value.sum()), 2)
            else:
                out[name] = [str(v) for v in value]
    return out


CASES = {
    "KS, adult and two children, no earnings": dict(
        state="KS",
        county="JOHNSON_COUNTY_KS",
        kids=[8, 5],
        earnings=0,
        outputs=["ks_tanf_assistance_unit_size", "ks_tanf_county_group", "ks_tanf"],
    ),
    "KS, adult and one child, $18,000 earnings": dict(
        state="KS",
        county="JOHNSON_COUNTY_KS",
        kids=[8],
        earnings=18_000,
        outputs=["ks_tanf_assistance_unit_size", "ks_tanf"],
    ),
    "CA, adult and two children, no earnings": dict(
        state="CA",
        county="LOS_ANGELES_COUNTY_CA",
        kids=[8, 5],
        earnings=0,
        outputs=["ca_tanf_assistance_unit_size", "ca_tanf_exempt", "ca_tanf"],
    ),
    "CA, adult and two children, $48,000 earnings": dict(
        state="CA",
        county="LOS_ANGELES_COUNTY_CA",
        kids=[8, 5],
        earnings=48_000,
        outputs=["ca_tanf_assistance_unit_size", "ca_tanf_exempt", "ca_tanf"],
    ),
    "MO, single adult, $18,000 earnings, $10,000 in the bank": dict(
        state="MO",
        county=None,
        kids=[],
        earnings=18_000,
        person={"is_disabled": True, "bank_account_assets": 10_000},
        outputs=[
            "is_ssi_recipient_for_medicaid",
            "is_adult_for_medicaid",
            "medicaid_category",
            "is_medicaid_eligible",
            "medicaid_cost",
            "aca_ptc",
        ],
    ),
    "TX, single adult, $30,000 earnings": dict(
        state="TX",
        county="DALLAS_COUNTY_TX",
        kids=[],
        earnings=30_000,
        outputs=[
            "is_ssi_recipient_for_medicaid",
            "medicaid_category",
            "is_medicaid_eligible",
            "medicaid_cost",
            "aca_ptc",
        ],
    ),
    "OH, single adult, $18,000 earnings": dict(
        state="OH",
        county=None,
        kids=[],
        earnings=18_000,
        outputs=["medicaid_category", "is_medicaid_eligible", "medicaid_cost"],
    ),
    "AZ, single adult aged 40, $1,500 earnings, renter": dict(
        state="AZ",
        county=None,
        kids=[],
        earnings=1_500,
        person={"pre_subsidy_rent": 9_600},
        outputs=["az_property_tax_credit_eligible", "az_property_tax_credit"],
    ),
}

for name, case in CASES.items():
    print("CASE", name, flush=True)
    for label, months in PATTERNS.items():
        try:
            print("   ", label, run(months=months, **case), flush=True)
        except Exception as error:
            print("   ", label, "ERROR", type(error).__name__, str(error)[:300], flush=True)
