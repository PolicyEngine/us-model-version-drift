"""One version of the model: worker2.py <tree> <core folder> <label> <out.json> <folder with homes2.py>."""
import json, sys, time
sys.dont_write_bytecode = True
TREE, CORE, LABEL, OUT, HERE = sys.argv[1:6]
sys.path[:0] = [CORE, TREE, HERE]
import homes2 as H
import policyengine_us
assert policyengine_us.__file__.startswith(TREE), policyengine_us.__file__
start = time.time(); say = lambda *a: print(LABEL, *a, f"{time.time() - start:.0f} s", flush=True)
ALL = [(f"h{i}", h) for i, h in enumerate(H.homes())]; NAMED = [x for x in ALL if x[1]["kind"] == "named"]


def grants(pairs, extra=(), change=None, years=H.YEARS):
    s = H.situation(pairs, years, extra)
    if change: change(s, years)
    sim = policyengine_us.Simulation(situation=s); names = list(s["spm_units"]); keep = {n for n, _ in pairs}; out = {n: [] for n in names if n in keep}
    for y in years:
        a, b = (sim.calculate("dc_tanf", f"{y}-{m}").astype(float) for m in ("01", "10"))
        for i, n in enumerate(names):
            if n in keep: out[n] += [round(float(9 * a[i] + 3 * b[i]), 2)]
    return out


def website(s, years):
    """As policyengine.org's API: every plain input that is left out gets its default for the year."""
    system = policyengine_us.CountryTaxBenefitSystem(); group = {"person": "people", "tax_unit": "tax_units", "spm_unit": "spm_units", "household": "households"}; count = 0
    for v in system.variables.values():
        if v.entity.key not in group or not v.is_input_variable() or v.definition_period not in ("year", "month", "eternity") or v.name in ("members",): continue
        d = v.default_value; d = getattr(d, "name", d)
        if not isinstance(d, (bool, int, float, str)): continue
        count += 1
        for e in s[group[v.entity.key]].values():
            if v.name not in e: e[v.name] = {str(y): d for y in years}
    say("plain inputs filled:", count)


def neighbors(s, years):
    """A family at the end that enters is_parent, a total of its savings and the children's parents."""
    y = lambda v: {str(k): v for k in years}
    s["people"] |= {"z1": {"age": y(40), "is_parent": y(True), "person_id": y(900001), "own_children_in_household": y(1)}, "z2": {"age": y(9), "is_tax_unit_dependent": y(True), "person_id": y(900002), "parent_1_id": y(900001), "parent_2_id": y(900003)}}
    s["tax_units"]["z"] = {"members": ["z1", "z2"]}; s["households"]["z"] = {"members": ["z1", "z2"], "state_code": y("DC")}
    s["spm_units"]["z"] = {"members": ["z1", "z2"], "spm_unit_cash_assets": y(2000), "childcare_expenses": y(0)}


r = {"all": grants(ALL)}; say(len(ALL), "homes")
r["pooled"] = grants([(f"p{i}", h) for i, h in enumerate(H.pooled())], ("pooled",)); say("totals of savings")
r["neighbor"] = grants(ALL, change=neighbors); say("beside a family that enters is_parent and a total")
if LABEL != "before":
    some = NAMED[::3] + [x for x in NAMED if x[1]["name"].startswith(("A1 ", "Z"))]; some = list({n: (n, h) for n, h in some}.values())[:34]
    r["website"] = grants(some, change=website, years=(2026,)); say("website")
r["years"] = {}
for year in range(2011, 2026):
    try: got = grants(NAMED, years=(year,))
    except Exception as e: got = {n: [f"STOP {type(e).__name__}"] for n, _ in NAMED}
    r["years"] |= {f"{year}|{n}": v[0] for n, v in got.items()}
say("years"); json.dump(r, open(OUT, "w"))
