"""One tree: the model's amounts for the named and the made-up households. argv: core, tree, folder, label."""
import json, os, sys, time

core, tree, folder, label = sys.argv[1:5]
sys.path[:0] = [core, tree, folder]
os.chdir(tree)
import homes, table  # noqa: E402
from policyengine_core.simulations import SimulationBuilder  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

system, out, t0 = CountryTaxBenefitSystem(), {"named": [], "groups": []}, time.time()


def built(situation, year):
    builder = SimulationBuilder(); builder.set_default_period(year)
    return builder.build_from_dict(system, situation)


def value(make, name, year):
    try:
        return [round(float(x), 4) for x in make().calculate(name, year)]
    except Exception as e:
        return f"stops: {type(e).__name__}: {str(e)[:110]}"


for row in table.FUEL:
    name, year, people, state, law, extra = (*row, "")[:6]
    s = table.single(people, state, year, extra)
    a, b = value(lambda: Simulation(situation=s), "va_eap", year), value(lambda: built(s, year), "va_eap", year)
    out["named"].append((name, year, a, a == b, law))
for name, people, bill, law in table.COOL:
    s = table.single(people, {"2026": "VA"}, 2026, bill=bill)
    a, b = value(lambda: Simulation(situation=s), "va_eap_cooling", 2026), value(lambda: built(s, 2026), "va_eap_cooling", 2026)
    out["named"].append((name, 2026, a, a == b, law))
print(label, "named", round(time.time() - t0), "s", flush=True)
for name, year, made, kind in homes.groups():
    amounts = []
    for i in range(0, len(made), 300):
        part = homes.situation(made[i : i + 300], year)
        got = value(lambda: Simulation(situation=part), "va_eap" if kind == "fuel" else "va_eap_cooling", year)
        amounts += got if isinstance(got, list) else [got] * len(made[i : i + 300])
    out["groups"].append((name, amounts))
    print(label, name, len(amounts), round(time.time() - t0), "s", flush=True)
json.dump(out, open(f"/w/amounts-{label}.json", "w"))
