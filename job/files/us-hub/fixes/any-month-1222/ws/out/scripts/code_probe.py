"""Direct checks of any_month, and single households, against one tree."""
import json, sys

import numpy as np
from code_lib import households, set_flags

label = sys.argv[1]
import policyengine_us
from policyengine_us import Simulation
from policyengine_us.model_api import ADD, MONTH, YEAR, add
from policyengine_us.system import system
from policyengine_core.periods import period as P
import policyengine_us.tools.general as general

print("##", label, policyengine_us.__file__)
listed = {}
for path in ("gov.fcc.acp.categorical_eligibility", "gov.fcc.lifeline.categorical_eligibility", "gov.fcc.lifeline.tribal_categorical_eligibility", "gov.ed.pell_grant.efc.simplified.benefits",
             "gov.states.ca.calepa.carb.cvrp.increased_rebate.categorical_eligibility", "gov.states.ca.cpuc.care.eligibility.categorical", "gov.states.ca.cpuc.care.eligibility.tribal_categorical",
             "gov.states.ca.cdss.tanf.cash.exempt", "gov.states.dc.dhs.power.disqualifying_benefits", "gov.states.il.dceo.ihwap.eligibility.categorical_eligibility",
             "gov.states.hi.dhs.liheap.payment.disabled_member_sources", "gov.usda.disabled_programs"):
    node = system.parameters
    for part in path.split("."):
        node = getattr(node, part)
    listed[path] = list(node("2026-01-01"))
if label == "new":
    print("# names in the lists: entity, period, type, computed or entered")
    for path, names in listed.items():
        print(path)
        for n in names:
            v = system.variables[n]
            print("   ", n, v.entity.key, v.definition_period, v.value_type.__name__, v.quantity_type, "computed" if v.formulas or v.adds else "entered", "formula" if v.is_input_variable() is False else "input")
    v = system.variables["msp_eligible"]
    print("    msp_eligible", v.definition_period, v.value_type.__name__, "computed" if v.formulas else "entered")
    print("monthly yes/no variables:", sum(v.definition_period == MONTH and v.value_type is bool for v in system.variables.values()))


def months(year, on):
    return {f"{year}-{m:02d}": m in on for m in range(1, 13)}


def small(year=2026, **extra):
    people = {k: {"age": {str(year): a}} for k, a in dict(a=40, b=38, c=5, d=70).items()}
    return dict(people=people, tax_units={"t1": {"members": ["a", "b", "c"]}, "t2": {"members": ["d"]}}, families={"f": {"members": list("abcd")}},
                marital_units={"m1": {"members": ["a", "b"]}, "m2": {"members": ["c"]}, "m3": {"members": ["d"]}},
                spm_units={"s1": {"members": ["a", "b", "c"]}, "s2": {"members": ["d"]}}, households={"h": {"members": list("abcd"), "state_code": {str(year): "CA"}}})


def show(title, function):
    try:
        value = function()
        print(f"{title}: {np.asarray(value).tolist()} {np.asarray(value).dtype}")
    except Exception as error:
        print(f"{title}: raises {type(error).__name__}: {str(error)[:150]}")


if hasattr(general, "any_month"):
    any_month = general.any_month
    s = small()
    s["people"]["b"]["receives_ssi"] = months(2026, [6])
    s["people"]["b"]["self_employment_income"] = {"2026": -500}
    s["people"]["a"]["self_employment_income"] = {"2026": 0}
    s["people"]["d"]["self_employment_income"] = {"2026": -300}
    s["spm_units"]["s2"]["receives_snap"] = months(2026, [2, 3])
    sim = Simulation(situation=s)
    year = P("2026")
    person, spm, tax, home = (sim.populations[k] for k in ("person", "spm_unit", "tax_unit", "household"))
    show("person own, June for b", lambda: any_month(person, year, "receives_ssi"))
    show("person own as a list", lambda: any_month(person, year, ["receives_ssi"]))
    show("unit reading its members", lambda: any_month(spm, year, "receives_ssi"))
    show("unit reading its own, Feb-Mar for s2", lambda: any_month(spm, year, "receives_snap"))
    show("tax unit reading an SPM unit's flag", lambda: any_month(tax, year, "receives_snap"))
    show("household reading an SPM unit's flag", lambda: any_month(home, year, ["receives_snap"]))
    show("person.tax_unit, a list of flags only", lambda: any_month(person.tax_unit, year, ["receives_snap", "receives_ssi"]))
    show("person.spm_unit, one flag", lambda: any_month(person.spm_unit, year, "receives_ssi"))
    show("a unit's flag asked for a person", lambda: any_month(person, year, "receives_snap"))
    show("empty list", lambda: any_month(spm, year, []))
    show("no list (None)", lambda: any_month(spm, year, None))
    show("add with None", lambda: add(spm, year, None) > 0)
    show("yearly flag as a name", lambda: any_month(person, year, "is_disabled"))
    show("negative amount alone", lambda: any_month(person, year, ["self_employment_income"]))
    show("negative amount and a June flag, any_month", lambda: any_month(person, year, ["self_employment_income", "receives_ssi"]))
    s2 = small()
    s2["people"]["b"].update(receives_ssi=months(2026, range(1, 13)), self_employment_income={"2026": -500})
    sim2 = Simulation(situation=s2)
    pop2 = sim2.populations["person"]
    show("flag true all year and -500: main's add > 0", lambda: add(pop2, year, ["self_employment_income", "receives_ssi"]) > 0)
    show("flag true all year and -500: any_month", lambda: any_month(pop2, year, ["self_employment_income", "receives_ssi"]))
    show("fiscal year from April 2026 (June in it)", lambda: any_month(person, P("year:2026-04"), "receives_ssi"))
    show("year from July 2026 (flag carried from December)", lambda: any_month(person, P("year:2026-07"), "receives_ssi"))
    show("one month, June", lambda: any_month(person, P("2026-06"), "receives_ssi"))
    show("one month, May", lambda: any_month(person, P("2026-05"), ["receives_ssi"]))
    show("three-month period from May", lambda: any_month(person, P("month:2026-05:3"), "receives_ssi"))
    s3 = small()
    s3["people"]["a"]["receives_ssi"] = {"2026": True}
    sim3 = Simulation(situation=s3)
    show("one yearly input", lambda: any_month(sim3.populations["person"], year, "receives_ssi"))
    sim4 = Simulation(situation=small(2027))
    sim4.set_input("receives_ssi", "2026", np.array([True, False, False, False]))
    show("entered for 2026 only, read for 2027", lambda: any_month(sim4.populations["person"], P("2027"), "receives_ssi"))
    show("Core's ADD option on the same read", lambda: add(person, year, ["receives_ssi"], options=[ADD]) > 0)
    show("  and the plain yearly read after it", lambda: sim.calculate("receives_ssi", 2026))
    show("Core's ADD option, household reading an SPM unit's flag", lambda: add(home, year, ["receives_snap"], options=[ADD]) > 0)
    big = Simulation(situation=households(400, 5, 2026, system))
    set_flags(big, 2026, "vary", 5)
    entity_of = {"gov.ed.": "tax_unit", "gov.states.ca.cpuc": "household", "gov.states.hi": "person", "gov.usda": "person"}
    for path, names in listed.items():
        population = big.populations[next((e for k, e in entity_of.items() if path.startswith(k)), "spm_unit")]
        x, y, z = any_month(population, year, names), add(population, year, names, options=[ADD]) > 0, add(population, year, names) > 0
        print(f"list {path}: any_month true {int(x.sum())}, ADD option true {int(y.sum())}, they differ {int((x != y).sum())}, main's read true {int(z.sum())}")


def one(state, year, age, **person):
    return dict(people={"p": {"age": {str(year): age}, **{k: v if isinstance(v, dict) else {str(year): v} for k, v in person.items()}}}, households={"h": {"members": ["p"], "state_code": {str(year): state}}})


print("# one Ohio person aged 70 in 2031 with $60,000 of wages, Medicare and Part D")
for title, on in (("none", []), ("every month", range(1, 13)), ("December", [12]), ("January to November", range(1, 12)), ("June", [6])):
    sim = Simulation(situation=one("OH", 2031, 70, medicare_enrolled=True, medicare_part_d_enrolled=True, takes_up_part_d_lis_if_eligible=True, medicaid_enrolled=False,
                                   employment_income=60000, msp_eligible=months(2031, on), part_d_lis_deemed_in_second_half={"2030": False}))
    print("  ", title, bool(sim.calculate("part_d_lis_deemed_eligible", 2031)[0]), float(sim.calculate("part_d_lis", 2031)[0]))

print("# family with a child of 4, $150,000 of wages, reported SSI for the child")
for title, on in (("every month", range(1, 13)), ("December", [12]), ("January to November", range(1, 12)), ("June", [6])):
    s = dict(people={"p": {"age": {"2026": 35}, "employment_income": {"2026": 150000}}, "k": {"age": {"2026": 4}, "receives_ssi": months(2026, on)}},
             households={"h": {"members": ["p", "k"], "state_code": {"2026": "OH"}}})
    sim = Simulation(situation=s)
    print("  ", title, {n: np.asarray(sim.calculate(n, 2026)).tolist() for n in ("is_head_start_categorically_eligible", "is_head_start_eligible", "head_start", "head_start_qualifying_months", "meets_school_meal_categorical_eligibility")})

print("# a California unit whose listed amounts sum below zero")
s = one("CA", 2026, 40, workers_compensation=-100.0)
sim = Simulation(situation=s)
print("  ca_tanf_exempt", sim.calculate("ca_tanf_exempt", 2026).tolist())
s = one("DC", 2026, 40, unemployment_compensation=-100.0)
sim = Simulation(situation=s)
print("  dc_power_has_disqualifying_benefits", sim.calculate("dc_power_has_disqualifying_benefits", 2026).tolist())

print("# years before the lists start")
for name, state, year in (("ca_care_categorically_eligible", "CA", 2014), ("ca_care_categorically_eligible", "CA", 2015), ("is_lifeline_eligible", "CA", 2014), ("is_lifeline_eligible", "CA", 2015), ("is_acp_eligible", "CA", 2016),
                          ("pell_grant_simplified_formula_applies", "CA", 2015), ("ca_tanf_exempt", "CA", 2014), ("ca_tanf_exempt", "CA", 2015), ("il_ihwap_categorically_eligible", "IL", 2016), ("is_usda_disabled", "IL", 2014)):
    show(f"  {name} {year}", lambda: Simulation(situation=one(state, year, 40)).calculate(name, year))
