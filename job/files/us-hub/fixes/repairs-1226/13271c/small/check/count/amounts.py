"""One tree: the model's amounts. argv: core, tree, folder, label."""
import json, os, sys, time
core, tree, folder, label = sys.argv[1:5]
sys.path[:0] = [core, tree, folder]; os.chdir(tree)
import draw, named  # noqa: E402
from policyengine_us import Simulation  # noqa: E402

t0 = time.time(); out = {"named": [], "homes": {}}


def value(situation, name, year):
    try: return [round(float(x), 4) for x in Simulation(situation=situation).calculate(name, year)]
    except Exception as e: return f"stops: {type(e).__name__}: {str(e)[:160]}"


for name, year, people, bill, *_ in named.COOLING: out["named"].append(value(named.situation(people, year, bill), "va_eap_cooling", year))
out["named"].append(value(named.fuel_situation(named.FUEL_ROW[2]), "va_eap", 2026))
homes, fuel = draw.groups()
for year, made in homes.items():
    got = []
    for i in range(0, len(made), 300):
        v = value(draw.situation(made[i : i + 300], year), "va_eap_cooling", year); got += v if isinstance(v, list) else [v] * len(made[i : i + 300])
    out["homes"][str(year)] = got
some = homes[2026][:600]; out["homes"]["model's SSI"] = value(draw.ssi_left_to_the_model(some, 2026), "va_eap_cooling", 2026)
out["homes"]["fuel"] = value(fuel, "va_eap", 2026)
json.dump(out, open(f"/w/mine-{label}.json", "w")); print(label, "done", round(time.time() - t0), "s", flush=True)
