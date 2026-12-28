"""One version of the model on the made-up homes. Arguments: tree, core folder, output file."""
import collections, json, os, sys, time
TREE, CORE, OUT = sys.argv[1:4]
sys.path[:0] = [CORE, TREE, os.path.dirname(os.path.abspath(__file__))]; os.chdir(TREE)
import numpy as np, policyengine_us
from policyengine_us import Simulation
from homes import YEARS, build, calculated, homes
assert policyengine_us.__file__.startswith(TREE + "/"), policyengine_us.__file__
AMOUNT = {"CO": "co_child_care_subsidies", "MO": "mo_tanf", "NC": "nc_tanf", "OH": "oh_child_care_subsidies"}
H = homes(); began = time.time(); errors = collections.Counter(); amounts, children, twins = {}, {}, {}
def ask(group, year, old, what):
    """{home: amount}. A stop gives None: the group is split until the homes that stop are alone; if the first four homes stop alone, everybody does."""
    try:
        sim = Simulation(situation=build(group, year, old)); ids = [int(str(x)[1:]) for x in sim.populations["spm_unit"].ids]
        v = np.asarray(sim.calculate(what, str(year)), float)
        if len(v) != len(ids): v = np.bincount(sim.populations["spm_unit"].members_entity_id, weights=v, minlength=len(ids))
        return {n: round(float(x), 2) for n, x in zip(ids, v)}
    except Exception as e:
        errors[f"{year} {what}: {type(e).__name__} {str(e)[-150:]}"] += 1
        if len(group) == 1: return {group[0]["no"]: None}
        if len(group) > 8 and not any(v is not None for h in group[:4] for v in ask([h], year, old, what).values()): return {h["no"]: None for h in group}
        half = len(group) // 2; return ask(group[:half], year, old, what) | ask(group[half:], year, old, what)
def by_set(year, old, only=None):
    sets = collections.defaultdict(list)
    for h in H:
        if year in YEARS[h["state"]] and (only is None or only(h)): sets[calculated(h, year, old)].append(h)
    return sets
for year in sorted({y for ys in YEARS.values() for y in ys}):
    amounts[year] = {}; twins[year] = {}
    for key, group in by_set(year, True).items(): amounts[year] |= ask(group, year, True, AMOUNT[key[0]])
    # the same homes without their entries from before 2015
    for key, group in by_set(year, False, lambda h: h.get("old")).items(): twins[year] |= ask(group, year, False, AMOUNT[key[0]])
    if year <= 2016 or year == 2024:   # each child's eligibility, month by month, of homes without entries from before 2015
        group = [h for h in H if h["state"] == "CO" and not h["approved"]]; children[year] = {}
        for month in range(1, 13):
            try:
                if month in (1, 10): sim = Simulation(situation=build(group, year, False))
                v = np.asarray(sim.calculate("co_ccap_child_eligible", f"{year}-{month:02d}"), bool).tolist()
                children[year][month] = {str(p): x for p, x in zip(sim.populations["person"].ids, v) if "k" in str(p)}
            except Exception as e: errors[f"{year}-{month:02d} child: {type(e).__name__} {str(e)[-120:]}"] += 1; children[year][month] = None
    print(year, round(time.time() - began), "s", flush=True)
# families alone, and one that entered something for 2014 beside others that entered nothing
alone = {h["no"]: ask([h], 2026, True, AMOUNT[h["state"]])[h["no"]] for h in H[:12] + H[400:408] + H[650:658] + H[850:856]}
mixed = [h for h in H if h["state"] == "CO" and not h["approved"]][:60]
beside = ask(mixed, 2026, True, AMOUNT["CO"])
json.dump({"amounts": amounts, "twins": twins, "children": children, "alone": alone, "beside": beside, "errors": errors}, open(OUT, "w"))
for e, n in errors.most_common(12): print(n, "x", e, flush=True)
