"""Dollar effect of one, some or all months of reported SSI on yearly rules. Synthetic households only."""
import copy

from policyengine_us import CountryTaxBenefitSystem, Simulation

SYSTEM = CountryTaxBenefitSystem()
Y = "2026"
MONTHS = [f"{Y}-{m:02d}" for m in range(1, 13)]


def months(chosen):
    return {m: (i + 1) in chosen for i, m in enumerate(MONTHS)}


def flat(value):
    return {m: value for m in MONTHS}


PATTERNS = {
    "none": set(),
    "Jan": {1},
    "Jan-Jun": set(range(1, 7)),
    "Jun-Dec": set(range(6, 13)),
    "Dec": {12},
    "all": set(range(1, 13)),
}


def household(people, state, spm=None, hh=None):
    members = list(people)
    situation = {
        "people": {},
        "families": {"f": {"members": members}},
        "marital_units": {},
        "tax_units": {"t": {"members": members}},
        "spm_units": {"s": {"members": members}},
        "households": {"h": {"members": members, "state_code": {Y: state}}},
    }
    for name, facts in people.items():
        person = {"ssi": flat(0)}
        for key, value in facts.items():
            person[key] = value if isinstance(value, dict) else {Y: value}
        situation["people"][name] = person
        situation["marital_units"][f"m_{name}"] = {"members": [name]}
    for target, facts in (("spm_units", spm), ("households", hh)):
        unit = next(iter(situation[target].values()))
        for key, value in (facts or {}).items():
            unit[key] = value if isinstance(value, dict) else {Y: value}
    return situation


def run(title, situation, ssi_people, outputs, patterns=PATTERNS):
    print(f"\n## {title}")
    for label, chosen in patterns.items():
        case = copy.deepcopy(situation)
        for person in ssi_people:
            use = chosen[person] if isinstance(chosen, dict) else chosen
            case["people"][person]["receives_ssi"] = months(use)
        try:
            sim = Simulation(tax_benefit_system=SYSTEM, situation=case)
        except Exception as error:
            print(label, "BUILD ERROR", repr(error)[:300])
            continue
        row = []
        for name in outputs:
            variable = SYSTEM.get_variable(name)
            try:
                if variable.definition_period == "month" and variable.value_type is float:
                    values = [sim.calculate(name, m) for m in MONTHS]
                    row.append(f"{name}={round(float(sum(v.sum() for v in values)), 2)}")
                elif variable.definition_period == "month":
                    row.append(f"{name}(Jan,Jul,Dec)={[sim.calculate(name, m).tolist() for m in (MONTHS[0], MONTHS[6], MONTHS[11])]}")
                else:
                    row.append(f"{name}={sim.calculate(name, Y).tolist()}")
            except Exception as error:
                row.append(f"{name}=ERROR {repr(error)[:160]}")
        print(f"{label:8s}", "; ".join(row))



CODE_C = flat("CHILD_IN_PARENTAL_HOUSEHOLD")
NY = ["ny_heap", "ny_heap_eligible", "ny_heap_household_size", "ny_heap_vulnerable", "ny_heap_countable_income", "ny_heap_income_limit", "ny_heap_tier_one", "ny_heap_is_excluded_person"]
SHORT = {"none": set(), "Jan": {1}, "Jun": {6}, "Dec": {12}, "all": set(range(1, 13))}
for pay in (30_000, 48_000):
    run(f"NY parent 32 earning {pay} and child 3, federal Code C, child reports SSI, oil heat",
        household({"parent": {"age": 32, "employment_income": pay},
                   "child": {"age": 3, "ssi_federal_living_arrangement": CODE_C}}, "NY",
                  {"heating_type": "FUEL_OIL", "fuel_oil_expense": 2_800}), ["child"], NY, SHORT)

CA = ["ca_tanf", "ca_tanf_exempt", "ca_tanf_assistance_unit_size", "ca_tanf_maximum_payment"]
for forced in (True, False):
    run(f"CA parent and two children, exempt level set to {forced}",
        household({"parent": {"age": 35}, "child1": {"age": 8}, "child2": {"age": 6}}, "CA",
                  {"ca_tanf_exempt": forced}, {"county": "LOS_ANGELES_COUNTY_CA"}), ["child1"], CA, SHORT)

run("Lifeline adult 40 in Texas earning 40,000 with phone and internet bills",
    household({"adult": {"age": 40, "employment_income": 40_000}}, "TX", {"phone_cost": 600, "broadband_cost": 600}),
    ["adult"], ["lifeline", "is_lifeline_eligible"], SHORT)
run("LA adult 40, earns 18,000",
    household({"adult": {"age": 40, "employment_income": 18_000}}, "LA",
              {"heating_type": "ELECTRICITY", "pre_subsidy_electricity_expense": 2_400}),
    ["adult"], ["la_liheap_matrix_amount"], SHORT)
