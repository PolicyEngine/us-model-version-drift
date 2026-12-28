"""One version of the model on the made-up homes. Arguments: tree, core folder, output file."""
import collections, json, os, sys, time
TREE, CORE, OUT = sys.argv[1:4]
sys.path[:0] = [CORE, TREE, os.path.dirname(os.path.abspath(__file__))]; os.chdir(TREE)
import numpy as np, policyengine_us
from policyengine_core.enums import Enum
from policyengine_us import CountryTaxBenefitSystem, Simulation
from homes import build, entries, homes
assert policyengine_us.__file__.startswith(TREE + "/"), policyengine_us.__file__
T = CountryTaxBenefitSystem(); H = homes(); began = time.time(); notes = collections.Counter()
plain = {n: v for n, v in T.variables.items() if v.is_input_variable()}
def calculated(h):
    persons, unit, house = entries(h, 2026)
    return tuple(sorted({n for e in (*persons, unit, house) for n in e if n not in plain}))
sets = collections.defaultdict(list)
for h in H: sets[calculated(h)].append(h)
print("homes by the calculated variables that they enter:", {k: len(v) for k, v in sets.items()}, flush=True)
def read(sim, year):
    ids = [str(x) for x in sim.populations["spm_unit"].ids]; out = {}
    for what in ("va_tanf", "snap"):
        for i, x in zip(ids, np.asarray(sim.calculate(what, str(year)), float)): out.setdefault(i[1:], []).append(round(float(x), 2))
    return out
def fill(sim, year):
    """Every plain input without an entry gets its default for the year, as if entered."""
    done = 0
    for name, v in plain.items():
        holder = sim.get_holder(name)
        if holder.get_input_periods(sim.branch_name): continue
        try: sim.set_input(name, str(year), v.default_array(sim.populations[v.entity.key].count)); done += 1
        except Exception as e: notes[f"default of {name}: {type(e).__name__} {str(e)[:90]}"] += 1
    return done
result = {"entered": {}, "defaults": {}, "alone": {}, "website": {}}
for year in (2025, 2026):
    a, b = result["entered"][year], result["defaults"][year] = {}, {}
    for key, group in sets.items():
        a |= read(Simulation(situation=build(group, year)), year)
        sim = Simulation(situation=build(group, year)); done = fill(sim, year); b |= read(sim, year)
    print(year, round(time.time() - began), "s, inputs filled in the last group:", done, "of", len(plain), flush=True)
some = [h for k in dict.fromkeys(h["kind"] for h in H) for h in [x for x in H if x["kind"] == k][:4]]
for h in some: result["alone"] |= read(Simulation(situation=build([h], 2026)), 2026)
print("alone done", round(time.time() - began), "s", flush=True)
# the website's own way: the defaults stand in the household's JSON
D = {}
for name, v in plain.items():
    value = v.default_value
    if isinstance(value, Enum): value = value.name
    if isinstance(value, (bool, int, float, str)): D.setdefault(v.entity.plural, {})[name] = value
print("defaults in the JSON:", {k: len(x) for k, x in D.items()}, flush=True)
for key, group in sets.items():
    part = [h for h in group if h in some or h["kind"] == "college part-time"][:30]
    if not part: continue
    try: result["website"] |= read(Simulation(situation=build(part, 2026, D)), 2026)
    except Exception as e: notes[f"website JSON {key}: {type(e).__name__} {str(e)[-200:]}"] += 1
print("website done", round(time.time() - began), "s", flush=True)
result["notes"] = notes; json.dump(result, open(OUT, "w"))
for e, n in notes.most_common(12): print(n, "x", e, flush=True)
