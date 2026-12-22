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


NC = ["nc_tanf", "nc_tanf_household_size", "nc_tanf_eligible", "nc_tanf_countable_earned_income", "nc_tanf_countable_resources"]
run("NC parent 30 and child 8, no income, parent reports SSI",
    household({"parent": {"age": 30}, "child": {"age": 8}}, "NC"), ["parent"], NC)
run("NC same family, parent earns 9,600 a year",
    household({"parent": {"age": 30, "employment_income": 9_600}, "child": {"age": 8}}, "NC"), ["parent"], NC)
run("NC parent with 5,000 in the bank",
    household({"parent": {"age": 30, "bank_account_assets": 5_000}, "child": {"age": 8}}, "NC",
              {"spm_unit_cash_assets": 5_000}), ["parent"], NC)

SNAP = ["snap", "is_usda_disabled", "has_snap_elderly_disabled_member", "snap_excess_shelter_expense_deduction"]
run("SNAP worker 45 in Texas, earns 18,000, rent 16,800",
    household({"adult": {"age": 45, "employment_income": 18_000, "weekly_hours_worked_before_lsr": 35,
                         "weekly_hours_worked": 35, "pre_subsidy_rent": 16_800}}, "TX"), ["adult"], SNAP)
run("SNAP parent 40 and child 8 in Texas, earns 24,000, rent 18,000",
    household({"parent": {"age": 40, "employment_income": 24_000, "weekly_hours_worked": 35, "pre_subsidy_rent": 18_000},
               "child": {"age": 8}}, "TX"), ["parent"], SNAP)

DC = ["dc_power", "dc_power_eligible", "dc_power_has_disqualifying_benefits", "dc_tanf_standard_payment"]
dc = household({"parent": {"age": 35, "is_incapable_of_self_care": True, "is_parent": flat(True)}, "child": {"age": 8}}, "DC",
               {"dc_tanf": flat(0)})
run("DC POWER parent 35 who cannot work and child 8, parent reports SSI", dc, ["parent"], DC)
run("DC POWER same family, only the child reports SSI", dc, ["child"], DC)

CA = ["ca_tanf", "ca_tanf_exempt", "ca_tanf_assistance_unit_size", "ca_tanf_maximum_payment", "ca_tanf_region1"]
ca = household({"parent": {"age": 35}, "child1": {"age": 8}, "child2": {"age": 6}}, "CA", None,
               {"county": "LOS_ANGELES_COUNTY_CA"})
run("CA parent and two children, parent reports SSI", ca, ["parent"], CA)
run("CA parent and two children, one child reports SSI", ca, ["child1"], CA)

NY = ["ny_heap", "ny_heap_eligible", "ny_heap_household_size", "ny_heap_vulnerable", "ny_heap_countable_income", "ny_heap_income_limit", "ny_heap_tier_one"]
for pay in (30_000, 48_000):
    run(f"NY parent 32 earning {pay} and child 3 who reports SSI, oil heat",
        household({"parent": {"age": 32, "employment_income": pay}, "child": {"age": 3}}, "NY",
                  {"heating_type": "FUEL_OIL", "fuel_oil_expense": 2_800}), ["child"], NY)
run("NY adult 40 alone, earns 45,000, reports SSI",
    household({"adult": {"age": 40, "employment_income": 45_000}}, "NY",
              {"heating_type": "FUEL_OIL", "fuel_oil_expense": 2_800}), ["adult"], NY)

VA = ["va_eap", "va_eap_income_eligible", "va_eap_countable_income", "va_eap_income_limit"]
va = household({"a": {"age": 45, "employment_income": 40_000}, "b": {"age": 50}}, "VA",
               {"heating_type": "NATURAL_GAS", "gas_expense": 1_200}, {"county": "FAIRFAX_COUNTY_VA"})
run("VA two adults, 40,000 of earnings; SSI in different months", va, ["a", "b"], VA,
    {"none": {"a": set(), "b": set()}, "a Jan-Mar, b Sep-Dec": {"a": {1, 2, 3}, "b": {9, 10, 11, 12}},
     "both Jan only": {"a": {1}, "b": {1}}, "both all year": {"a": set(range(1, 13)), "b": set(range(1, 13))}})

HI = ["hi_liheap", "hi_liheap_eligible", "hi_liheap_points", "hi_liheap_disabled_member"]
run("HI adult 40 renting in Honolulu, earns 24,000",
    household({"adult": {"age": 40, "employment_income": 24_000, "rent": 18_000}}, "HI",
              {"heating_type": "ELECTRICITY", "pre_subsidy_electricity_expense": 2_400},
              {"county": "HONOLULU_COUNTY_HI", "tenure_type": "RENTED"}), ["adult"], HI)

run("Lifeline adult 40 in Texas earning 40,000", household({"adult": {"age": 40, "employment_income": 40_000}}, "TX"),
    ["adult"], ["lifeline", "is_lifeline_eligible"])
