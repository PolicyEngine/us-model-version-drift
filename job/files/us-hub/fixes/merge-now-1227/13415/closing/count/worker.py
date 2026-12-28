"""One version of the model on the made-up homes. Arguments: tree, core folder, output file."""
import json, os, sys

TREE, CORE, OUT, HERE = sys.argv[1:5]
sys.path[:0] = [CORE, TREE, HERE]
os.chdir(TREE)
import numpy as np
import policyengine_us
from policyengine_us import Simulation
from policyengine_core.enums import Enum
import homes as H

assert policyengine_us.__file__.startswith(TREE), policyengine_us.__file__


def blanks(system, entered):
    """The default of every plain input that a household leaves out, as policyengine.org stores it. The data-year inputs are left out: the model refuses them beside stored calendar years, on main too."""
    for name, v in system.variables.items():
        if name in entered or "_data_year" in name or not v.is_input_variable() or v.definition_period not in ("year", "month", "eternity"):
            continue
        default = v.default_value.name if isinstance(v.default_value, Enum) else v.default_value
        if isinstance(default, (bool, int, float, str)):
            yield v, default


def names_in(s):
    return {k for group in s.values() for x in group.values() for k in x if k != "members"}


def result(sim):
    get = lambda name: [round(float(v), 2) for v in np.asarray(sim.calculate(name, H.YEAR))]
    return dict(paid=get("oh_liheap"), income=get("oh_liheap_countable_income"))


def run(some, said, stored):
    new = os.path.exists(TREE + "/policyengine_us/variables/household/demographic/person/disability_is_not_permanent_and_total.py")
    s = H.situation(some, said, new)
    if stored == "in the request":   # exactly as the website sends it, for a few homes
        for v, default in blanks(SYSTEM, ()):
            for x in s[v.entity.plural].values():
                x.setdefault(v.name, {str(H.YEAR): default})
    sim = Simulation(situation=s)
    if stored is True:
        done, failed = 0, []
        for v, default in blanks(sim.tax_benefit_system, names_in(s)):
            count = sim.get_population(v.entity.plural).count
            try:
                sim.set_input(v.name, H.YEAR, np.array([default] * count) if isinstance(default, str) else np.full(count, default))
                done += 1
            except Exception as e:
                failed.append(f"{v.name} {type(e).__name__}")
        print(said, "blanks stored:", done, "not stored:", len(failed), failed[:4], flush=True)
    return result(sim)


SYSTEM = policyengine_us.CountryTaxBenefitSystem()
out, bad = {}, 0
all_homes = H.homes()
named = [h for _, h in H.NAMED]


def attempt(label, *what):
    global bad
    try:
        return run(*what)
    except Exception as e:
        bad = 1
        print("STOPPED", label, type(e).__name__, str(e)[:600], flush=True)


for said in H.SAID:
    for stored in (False, True):
        key = f"{said}|{'every blank stored' if stored else 'own entries only'}"
        out[key] = attempt(key, all_homes, said, stored)
        if stored:   # one calculation for each named home and for 20 drawn ones, with the blanks in the request
            few = attempt(key + ", in the request", named + all_homes[:20], said, "in the request")
            paid = few and few["paid"][:len(named)]
            if few and out[key]:
                print(said, "20 homes with the blanks in the request get the same as in the count:", few["paid"][len(named):] == out[key]["paid"][:20], flush=True)
        else:
            paid = [(attempt(key + ", named", [h], said, False) or {"paid": ["stopped"]})["paid"][0] for h in named]
        out.setdefault("named", {}).update({f"{i}|{key}": v for i, v in enumerate(paid or [])})
json.dump(out, open(OUT, "w"))
print("done", len(all_homes), "homes, stopped:", bad)
