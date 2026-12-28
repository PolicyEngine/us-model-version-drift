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


def fill(sim, entered):
    """As policyengine.org does: the default for every plain input that the household leaves out."""
    done = failed = 0
    for name, variable in sim.tax_benefit_system.variables.items():
        if name in entered or variable.formulas or getattr(variable, "adds", None) or getattr(variable, "subtracts", None) or str(variable.definition_period) not in ("year", "month"):
            continue
        count, default = sim.get_population(variable.entity.plural).count, variable.default_value
        values = np.array([default.name] * count) if isinstance(default, Enum) else np.full(count, default)
        try:
            sim.set_input(name, H.YEAR, values)
            done += 1
        except Exception as e:
            failed += 1
            if failed <= 5:
                print("  not stored:", name, type(e).__name__, str(e).splitlines()[0][:120] if str(e) else "")
    return done, failed


def run(some, said, stored):
    new = os.path.exists(TREE + "/policyengine_us/variables/household/demographic/person/disability_is_not_permanent_and_total.py")
    s = H.situation(some, said, new)
    sim = Simulation(situation=s)
    if stored:
        entered = {k for group in s.values() for x in group.values() for k in x if k != "members"}
        print(said, "blanks stored and not storable:", fill(sim, entered), flush=True)
    get = lambda name: [round(float(v), 2) for v in np.asarray(sim.calculate(name, H.YEAR))]
    return dict(paid=get("oh_liheap"), income=get("oh_liheap_countable_income"))


out = {}
all_homes = H.homes()
for said in H.SAID:
    for stored in (False, True):
        key = f"{said}|{'every blank stored' if stored else 'own entries only'}"
        out[key] = run(all_homes, said, stored)
        named = [h for _, h in H.NAMED]   # with every blank stored, one calculation for all of them gives the same as one for each
        paid = run(named, said, True)["paid"] if stored else [run([h], said, False)["paid"][0] for h in named]
        out.setdefault("named", {}).update({f"{i}|{key}": v for i, v in enumerate(paid)})
json.dump(out, open(OUT, "w"))
print("done", len(all_homes), "homes")
