"""One version of the model: worker.py <tree> <core folder> <label> <out.json> <folder with homes.py>. All homes together, each beside another one, each alone, and a few for every year since 2011."""
import json, sys, time
sys.dont_write_bytecode = True
TREE, CORE, LABEL, OUT, HERE = sys.argv[1:6]
sys.path[:0] = [CORE, TREE, HERE]
import homes as H
import policyengine_us
assert policyengine_us.__file__.startswith(TREE), policyengine_us.__file__
start = time.time(); say = lambda *a: print(LABEL, *a, f"{time.time() - start:.0f} s", flush=True)
HOMES = [(f"h{i}", h) for i, h in enumerate(H.homes())]


def grants(pairs, months=(1, 10)):
    """Yearly grant of each home: nine months at the January amount and three at the October amount."""
    sim = policyengine_us.Simulation(situation=H.situation(pairs)); out = {}
    for y in H.YEARS:
        month = {m: sim.calculate("dc_tanf", f"{y}-{m:02}").astype(float) for m in months}
        if len(months) == 12:
            for m in months: assert abs(month[m] - month[1 if m < 10 else 10]).max() < .005, (y, m)
        out[y] = [round(float(9 * a + 3 * b), 2) for a, b in zip(month[1], month[10])]
    return {name: [out[y][i] for y in H.YEARS] for i, (name, _) in enumerate(pairs)}


result = {"together": grants(HOMES, tuple(range(1, 13)))}; say(len(HOMES), "homes together, all 36 months")
beside = []
for i, pair in enumerate(HOMES): beside += [(f"n{i}", HOMES[(i + 517) % len(HOMES)][1]), pair]
result["beside"] = {k: v for k, v in grants(beside).items() if k[0] == "h"}; say("each beside another home that stands before it")
if LABEL != "variant":
    result["alone"] = {}
    for i, pair in enumerate(HOMES):
        result["alone"].update(grants([pair]))
        if i % 300 == 0: say("alone", i + 1)
    say("each alone, done")
names = ("couple, child 9, grown child 20 with $180 of benefits", "couple, child 9, grown child 20 with nothing", "couple, child 9, grown child 20 with nothing, one parent on SSI", "parent on SSI, 1 child, adult with $161 of wages claims an unrelated child", "parent on SSI, 1 child, adult with $300 of benefits claims an unrelated child",
         "parent on SSI, 1 child, adult with $3,500 saved claims an unrelated child", "couple, only the one on SSI works 35 hours for $160, applicant", "one parent, one child, $160 in 35 hours", "parent earns $715, relative with $2,990, grandparent on SSI with $1,970")
few = [next(h for h in H.fixed() if h["name"] == n and h["mode"] == "none") for n in names]; result["years"] = {}
for year in range(2011, 2028):
    for n, h in zip(names, few):
        for month in (1, 10):
            try:
                sim = policyengine_us.Simulation(situation=H.situation([("a", h)], (year,))); v = round(float(sim.calculate("dc_tanf", f"{year}-{month:02}")[0]), 2)
            except Exception as e: v = f"STOP {type(e).__name__}"
            result["years"][f"{year}-{month:02}|{n}"] = v
say("years since 2011, stops:", sum(isinstance(v, str) for v in result["years"].values()), "of", len(result["years"]))
json.dump(result, open(OUT, "w")); say("done")
