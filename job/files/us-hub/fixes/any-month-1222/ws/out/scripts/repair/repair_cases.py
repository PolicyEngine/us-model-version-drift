"""Households with SSI, or a Medicare Savings Program, in some months: main, the change, and the first version of the change."""
import shutil, subprocess, sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from repair_lib import BASE, HERE, OUT, REPO, TMP, WS, child, git, main_tree

FIRST = TMP / "first-tree"
if len(sys.argv) < 2:
    main_tree()
    OUT.mkdir(parents=True, exist_ok=True)
    git("worktree", "add", "--detach", str(FIRST), "HEAD")
    subprocess.run(["git", "-C", str(FIRST), "apply", str(WS / "in/fixes.patch")], check=True)
    running = [(label, child(tree, HERE / "repair_cases.py", label, log=OUT / f"cases-{label}.log")) for label, tree in (("main", BASE), ("change", REPO), ("first", FIRST))]
    for label, process in running:
        print("=====", label, "exit", process.wait(), "\n" + (OUT / f"cases-{label}.log").read_text()[-14000:], flush=True)
    sys.exit()

from policyengine_us import Simulation

ALL = range(1, 13)
SOME = {"never": [], "January": [1], "June": [6], "December": [12], "January to November": range(1, 12), "all year": ALL}


def months(year, on):
    return {f"{year}-{m:02d}": m in on for m in ALL}


def run(title, year, state, people, outputs, unit=None, home=None, patterns=SOME, flag="receives_ssi"):
    print("#", title, year, flush=True)
    for label, on in patterns.items():
        y = str(year)
        persons = {}
        for i, person in enumerate(people):
            values = {k: v if isinstance(v, dict) else {y: v} for k, v in person.items() if k != "ON"}
            values.setdefault("ssi", {f"{year}-{m:02d}": 0 for m in ALL})
            mine = on[i] if isinstance(on, tuple) else (on if person.get("ON") else [])
            values[flag] = months(year, mine)
            persons[f"p{i}"] = values
        ids = list(persons)
        adults = [i for i in ids if persons[i]["age"][y] >= 18]
        s = Simulation(situation=dict(people=persons, families={"f": {"members": ids}}, tax_units={"t": {"members": ids}},
                                      spm_units={"s": {"members": ids, **{k: {y: v} for k, v in (unit or {}).items()}}},
                                      marital_units={f"m{i}": {"members": [i]} for i in ids},
                                      households={"h": {"members": ids, "state_code": {y: state}, **{k: {y: v} for k, v in (home or {}).items()}}}))
        row = {}
        for name in outputs:
            try:
                variable = s.tax_benefit_system.variables[name]
                if str(variable.definition_period).lower().endswith("month"):
                    row[name] = round(sum(float(s.calculate(name, f"{year}-{m:02d}").sum()) for m in ALL), 2)
                else:
                    value = s.calculate(name, year)
                    row[name] = round(float(value.sum()), 2) if value.dtype.kind == "f" else [str(v) for v in (value.decode_to_str() if hasattr(value, "decode_to_str") else value)]
            except Exception as error:
                row[name] = f"{type(error).__name__}: {str(error)[:150]}"
        print("   ", label.ljust(20), row, flush=True)


extra_help = dict(age=70, medicare_enrolled=True, medicare_part_d_enrolled=True, takes_up_part_d_lis_if_eligible=True, medicaid_enrolled=False,
                  employment_income=60_000, part_d_lis_deemed_in_second_half={"2030": False}, ON=True)
run("OH aged 70, $60,000 of wages, Medicare and Part D; months in a Medicare Savings Program", 2031, "OH", [extra_help], ["part_d_lis_deemed_eligible", "part_d_lis"], flag="msp_eligible")
run("AZ aged 40, $1,500 of wages, $9,600 of rent", 2025, "AZ", [dict(age=40, employment_income=1_500, rent=9_600, ON=True)], ["az_property_tax_credit_eligible", "az_property_tax_credit"])
run("TX aged 40, $40,000 of wages, phone and internet bills", 2026, "TX", [dict(age=40, employment_income=40_000, ON=True)], ["is_lifeline_eligible", "lifeline", "household_net_income"], unit=dict(phone_cost=400, broadband_cost=400))
run("HI aged 40, $24,000 of wages, Honolulu, gas bill", 2026, "HI", [dict(age=40, employment_income=24_000, ON=True)], ["hi_liheap_disabled_member", "hi_liheap"], unit=dict(heating_type="NATURAL_GAS", gas_expense=900, hi_tanf=0), home=dict(county="HONOLULU_COUNTY_HI"))
code_c = {"2026-01": "CHILD_IN_PARENTAL_HOUSEHOLD"}
run("NY parent aged 32, $48,000 of wages, child aged 3 in federal Code C with SSI, oil heat", 2026, "NY", [dict(age=32, employment_income=48_000), dict(age=3, ssi_federal_living_arrangement=code_c, ON=True)],
    ["ny_heap_household_size", "ny_heap_eligible", "ny_heap"], unit=dict(heating_type="FUEL_OIL", heating_expense=1_800, tanf=0, snap=0))
run("NY aged 40 alone, $45,000 of wages, federal own household, oil heat", 2026, "NY", [dict(age=40, employment_income=45_000, ssi_federal_living_arrangement={"2026-01": "OWN_HOUSEHOLD"}, ON=True)],
    ["ny_heap_categorically_eligible", "ny_heap"], unit=dict(heating_type="FUEL_OIL", heating_expense=1_800, tanf=0, snap=0))
va = dict(heating_type="NATURAL_GAS", heating_expense=1_500, gas_expense=1_500, pre_subsidy_electricity_expense=1_500, tanf=0, snap=0)
run("VA aged 45 and 50, $40,000 of wages", 2026, "VA", [dict(age=45, employment_income=40_000, ON=True), dict(age=50, ON=True)], ["va_eap_income_eligible", "va_eap", "va_eap_fuel_assistance", "va_eap_cooling_assistance"] , unit=va, home=dict(county="FAIRFAX_COUNTY_VA"),
    patterns={"never": ([], []), "January to November": (range(1, 12), range(1, 12)), "first January to March, second September to December": (range(1, 4), range(9, 13)), "all year": (ALL, ALL)})
run("VA aged 40, disabled, $12,000 of wages", 2026, "VA", [dict(age=40, employment_income=12_000, is_ssi_disabled=True, ON=True)], ["va_eap_disabled", "va_eap"], unit=va, home=dict(county="FAIRFAX_COUNTY_VA"))
nc = dict(pre_subsidy_electricity_expense=0)
for title, adult in (("no income", {}), ("$9,600 of wages", dict(employment_income=9_600)), ("$9,600 of unemployment pay", dict(unemployment_compensation=9_600)), ("$5,000 in the bank", dict(bank_account_assets=5_000))):
    run(f"NC parent aged 35 with a child of 5, parent on SSI, {title}", 2026, "NC", [dict(age=35, ON=True, **adult), dict(age=5)], ["nc_tanf_household_size", "nc_tanf"])
for state in ("IL", "MO", "VA", "CT"):
    run(f"{state} aged 70, $14,000 of Social Security, $1,000 in the bank", 2026, state, [dict(age=70, social_security_retirement=14_000, bank_account_assets=1_000, ON=True)], ["is_209b_ssi_recipient_for_medicaid", "is_209b_ssi_recipient_income_eligible_for_medicaid", "is_medicaid_eligible", "medicaid_category", "medicaid_cost"],
        patterns={k: SOME[k] for k in ("never", "June", "January to November", "all year")})
    run(f"{state} aged 40, blind, $30,000 of wages", 2026, state, [dict(age=40, is_blind=True, employment_income=30_000, bank_account_assets=1_000, ON=True)], ["is_209b_ssi_recipient_for_medicaid", "is_209b_ssi_recipient_income_eligible_for_medicaid", "is_medicaid_eligible", "medicaid_category", "medicaid_cost", "aca_ptc"],
        patterns={k: SOME[k] for k in ("never", "June", "January to November", "all year")})
run("TX aged 40, $30,000 of wages", 2026, "TX", [dict(age=40, employment_income=30_000, ON=True)], ["is_medicaid_eligible", "medicaid_cost", "aca_ptc"])
run("MO aged 40, disabled, $18,000 of wages, $10,000 in the bank", 2026, "MO", [dict(age=40, is_disabled=True, employment_income=18_000, bank_account_assets=10_000, ON=True)], ["is_adult_for_medicaid", "is_medicaid_eligible", "medicaid_cost", "aca_ptc"])
run("TX aged 45, $18,000 of wages, $16,800 of rent", 2026, "TX", [dict(age=45, employment_income=18_000, rent=16_800, ON=True)], ["is_usda_disabled", "snap"])
run("DC parent aged 35 who cannot work, child of 5, no TANF", 2026, "DC", [dict(age=35, is_incapable_of_self_care=True, is_disabled=True, ON=True), dict(age=5)], ["dc_power_has_disqualifying_benefits", "dc_power"], unit=dict(dc_tanf=0))
run("KS parent aged 40, children of 8 and 5, no income", 2026, "KS", [dict(age=40, ON=True), dict(age=8), dict(age=5)], ["ks_tanf_assistance_unit_size", "ks_tanf"], home=dict(county_str="JOHNSON_COUNTY_KS"))
run("CA parent aged 40, children of 8 and 5, no income", 2026, "CA", [dict(age=40, ON=True), dict(age=8), dict(age=5)], ["ca_tanf_assistance_unit_size", "ca_tanf_exempt", "ca_tanf"], home=dict(county_str="LOS_ANGELES_COUNTY_CA"))
run("CA parent aged 40 without SSI, one child on SSI, one not, no income", 2026, "CA", [dict(age=40), dict(age=8, ON=True), dict(age=5)], ["ca_tanf_assistance_unit_size", "ca_tanf_exempt", "ca_tanf"], home=dict(county_str="LOS_ANGELES_COUNTY_CA"))
constant = dict(age=70, medicare_enrolled=True, social_security_retirement=14_000, bank_account_assets=50_000, medicare_part_d_enrolled=True, takes_up_part_d_lis_if_eligible=True, medicaid_enrolled=False)
for year in (2026, 2027):
    y = str(year)
    s = Simulation(situation=dict(people={"a": {**{k: {y: v} for k, v in constant.items()}, "part_d_lis_deemed_in_second_half": {str(year - 1): False}}}, households={"h": {"members": ["a"], "state_code": {y: "CA"}}}))
    print("# CA aged 70, $14,000 of Social Security, $50,000 in the bank", year, "program months", [int(s.calculate("msp_eligible", f"{year}-{m:02d}")[0]) for m in ALL], "Extra Help", float(s.calculate("part_d_lis", year)[0]), flush=True)
