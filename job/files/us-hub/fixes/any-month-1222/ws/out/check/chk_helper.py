"""any_month against a plain Python count, for people, groups, groups of members, mixed lists, empty lists and odd periods."""
import itertools

import numpy as np
from policyengine_us import Simulation
from policyengine_us.model_api import MONTH, YEAR
from policyengine_us.system import system
from policyengine_us.tools.general import any_month
from policyengine_core.periods import period as P
from policyengine_core.commons.formulas import add

rng = np.random.default_rng(3303)
bad = 0


def check(title, got, want):
    global bad
    got, want = np.asarray(got), np.asarray(want)
    good = got.dtype == bool and got.shape == want.shape and (got == want).all()
    bad += not good
    print("ok " if good else "BAD", title, "" if good else f"{got.dtype} {got} wanted {want}", flush=True)


people = {f"p{i}": {"age": {"2026": 30}} for i in range(12)}
units = {"a": [0, 1, 2], "b": [3], "c": [4, 5], "d": [6, 7, 8, 9], "e": [10, 11]}
two = {"x": units["a"] + units["b"], "y": units["c"], "z": units["d"] + units["e"]}
g = lambda d: {k: {"members": [f"p{i}" for i in v]} for k, v in d.items()}
situation = dict(people=people, spm_units=g(units), tax_units=g(units), families=g(units), marital_units=g({str(i): [i] for i in range(12)}), households=g(two))
situation["households"]["x"]["state_code"] = {"2026": "TX"}
for trial in range(6):
    sim = Simulation(situation=situation)
    ssi_flag, snap_flag = {}, {}
    amounts = rng.choice([-50.0, -5.0, 0.0, 0.0, 0.0, 10.0, 60.0], size=(24, 12))
    ssdi = rng.choice([-100.0, 0.0, 0.0, 0.0, 40.0], size=12)
    disabled = rng.random(12) < 0.15
    for k, month in enumerate([f"{y}-{m:02d}" for y in (2026, 2027) for m in range(1, 13)]):
        ssi_flag[month] = rng.random(12) < 0.05
        snap_flag[month] = rng.random(5) < 0.08
        sim.set_input("receives_ssi", month, ssi_flag[month])
        sim.set_input("receives_snap", month, snap_flag[month])
        sim.set_input("ssi", month, amounts[k])
    sim.set_input("social_security_disability", "2026", ssdi)
    sim.set_input("is_disabled", "2026", disabled)
    person, spm, home = sim.populations["person"], sim.populations["spm_unit"], sim.populations["household"]
    keys = list(ssi_flag)
    year = slice(0, 12)
    any_ssi = np.array([ssi_flag[m] for m in keys[:12]]).any(axis=0)
    any_snap = np.array([snap_flag[m] for m in keys[:12]]).any(axis=0)
    total = amounts[:12].sum(axis=0)
    p26 = P("2026")
    check("person, own flag", any_month(person, p26, ["receives_ssi"]), any_ssi)
    check("group, own flag", any_month(spm, p26, ["receives_snap"]), any_snap)
    check("group, members' flag", any_month(spm, p26, ["receives_ssi"]), [any_ssi[v].any() for v in units.values()])
    check("home reading units' flag", any_month(home, p26, ["receives_snap"]), [any_snap[0] | any_snap[1], any_snap[2], any_snap[3] | any_snap[4]])
    check("members of a group", any_month(spm.members, p26, ["receives_ssi"]), any_ssi)
    check("mixed: monthly amount and flag", any_month(person, p26, ["ssi", "receives_ssi"]), (total > 0) | any_ssi)
    check("mixed: yearly amount, monthly amount, yearly flag, monthly flag", any_month(person, p26, ["social_security_disability", "is_disabled", "ssi", "receives_ssi"]),
          (ssdi + disabled + total > 0) | any_ssi)
    check("mixed, group", any_month(spm, p26, ["ssi", "receives_ssi", "receives_snap"]), np.array([(total[v].sum() > 0) | any_ssi[v].any() for v in units.values()]) | any_snap)
    check("amounts only: same as add", any_month(person, p26, ["ssi", "social_security_disability"]), add(person, p26, ["ssi", "social_security_disability"]) > 0)
    check("empty list", any_month(spm, p26, []), np.zeros(5, bool))
    check("tuple of names", any_month(person, p26, ("ssi", "receives_ssi")), (total > 0) | any_ssi)
    check("one month as the period", any_month(person, P("2026-04"), ["ssi", "receives_ssi"]), (amounts[3] > 0) | ssi_flag["2026-04"])
    check("October to September", any_month(person, P("year:2026-10"), ["receives_ssi"]), np.array([ssi_flag[m] for m in keys[9:21]]).any(axis=0))
    check("October to September, mixed", any_month(person, P("year:2026-10"), ["ssi", "receives_ssi"]), (amounts[9:21].sum(axis=0) > 0) | np.array([ssi_flag[m] for m in keys[9:21]]).any(axis=0))
    check("two years", any_month(person, P("year:2026:2"), ["receives_ssi"]), np.array([ssi_flag[m] for m in keys]).any(axis=0))
    check("a quarter", any_month(person, P("month:2026-04:3"), ["receives_ssi"]), np.array([ssi_flag[m] for m in keys[3:6]]).any(axis=0))
    before = np.array([sim.calculate("receives_ssi", m) for m in keys])
    check("inputs untouched", (before == np.array([ssi_flag[m] for m in keys])), np.ones((24, 12), bool))
    for title, entity, listed in (("home reading units' flag", home, ["receives_snap"]), ("person, own flag", person, ["receives_ssi"])):
        from policyengine_core.model_api import ADD
        got = add(entity, p26, listed, options=[ADD]) > 0
        want = any_month(entity, p26, listed)
        print("     add(options=[ADD]) equals the helper,", title + ":", bool((got == want).all()))
    seen = np.asarray(sim.calculate("receives_ssi", "2026"))
    print("     a yearly read afterwards is still December:", bool((seen == ssi_flag["2026-12"]).all()), seen.dtype)
for bad_call in ((spm, p26, ["employment_income", "nonsense_name"]), (person, p26, ["receives_snap"])):
    try:
        print("no error for", bad_call[2], any_month(*bad_call))
    except Exception as error:
        print("error for", bad_call[2], type(error).__name__, str(error)[:150])
print(bad, "bad")

print("\nMonthly yes/no names in each changed rule's lists, and whether the model computes them")
p = system.parameters("2026-01-01").gov
p23 = system.parameters("2023-01-01").gov
lists = {"acp": p23.fcc.acp.categorical_eligibility, "lifeline": p.fcc.lifeline.categorical_eligibility, "lifeline tribal": p.fcc.lifeline.tribal_categorical_eligibility,
         "care": p.states.ca.cpuc.care.eligibility.categorical, "care tribal": p.states.ca.cpuc.care.eligibility.tribal_categorical,
         "cvrp": p23.states.ca.calepa.carb.cvrp.increased_rebate.categorical_eligibility, "pell": p23.ed.pell_grant.efc.simplified.benefits,
         "ihwap": p.states.il.dceo.ihwap.eligibility.categorical_eligibility, "ihwap 2027": system.parameters("2027-01-01").gov.states.il.dceo.ihwap.eligibility.categorical_eligibility,
         "hi disabled": p.states.hi.dhs.liheap.payment.disabled_member_sources, "extra help": ["msp_eligible"]}
for title, listed in lists.items():
    rows = []
    for n in listed:
        v = system.variables[n]
        rows.append(f"{n}[{v.definition_period} {v.value_type.__name__} {v.quantity_type} {v.entity.key}{' computed' if v.formulas or v.adds else ' input'}]")
    print(title, "|", "; ".join(rows))
print("\nYearly variables that name a monthly yes/no flag in adds, subtracts or defined_for")
flags = {n for n, v in system.variables.items() if v.definition_period == MONTH and v.value_type is bool}
for n, v in sorted(system.variables.items()):
    if v.definition_period != YEAR:
        continue
    for field in ("adds", "subtracts", "defined_for"):
        value = getattr(v, field, None)
        if value is None:
            continue
        found = set()
        if isinstance(value, str):
            if value in flags:
                found = {value}
            elif field != "defined_for" and "." in value:
                node = system.parameters
                try:
                    for part in value.split("."):
                        node = getattr(node, part)
                    for year in range(2015, 2032):
                        found |= set(node(f"{year}-01-01")) & flags
                except Exception as error:
                    print("  ?", n, field, value, type(error).__name__)
        elif isinstance(value, (list, tuple)):
            found = set(value) & flags
        if found:
            print("  ", n, field, sorted(found))
print("\nParameter lists that hold a monthly yes/no flag")
from policyengine_core.parameters import Parameter
for node in system.parameters.get_descendants():
    if isinstance(node, Parameter):
        held = set()
        for item in node.values_list:
            if isinstance(item.value, list):
                held |= {x for x in item.value if isinstance(x, str)} & flags
        if held:
            print("  ", node.name, sorted(held))
