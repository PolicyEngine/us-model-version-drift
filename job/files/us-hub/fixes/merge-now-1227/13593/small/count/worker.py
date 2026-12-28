"""One version of the model: worker.py <tree> <core folder> <label> <out.json> <this folder>."""
import json, sys, time
from collections import defaultdict

sys.dont_write_bytecode = True
TREE, CORE, LABEL, OUT, HERE = sys.argv[1:6]
sys.path[:0] = [CORE, TREE, HERE]
import homes as H  # noqa: E402
import policyengine_us  # noqa: E402
from policyengine_us.system import system  # noqa: E402

Simulation = policyengine_us.Simulation
start = time.time()
say = lambda *a: print(LABEL, *a, f"{time.time() - start:.0f} s", flush=True)
MONTHLY = {n for n, v in system.variables.items() if v.definition_period == "month"}
CALCULATED = lambda n: bool(getattr(system.variables[n], "formulas", None) or getattr(system.variables[n], "adds", None) or getattr(system.variables[n], "subtracts", None))
DEFAULTS = {"rent": 0, "ct_ssp_monthly_mortgage_obligation": -1, "ct_ssp_lives_with_others": False, "ct_ssp_joint_shelter_obligation": False,
            "ssi_lives_in_medical_treatment_facility": False, "ssi_medicaid_pays_majority_of_care": False, "ct_ssp_resides_in_boarding_home": False}
UNIT_DEFAULTS = {"mortgage_payments": 0}


def place(s, name, h, defaults=False):
    """One home into the situation; returns the names of its people, the couple first."""
    y = h["year"]
    people, mortgage = H.entries(h)
    keys = [f"{name}_{i}" for i in range(len(people))]
    pair = 2 if h["spouse"] else 1
    for key, (yearly, monthly) in zip(keys, people):
        entry = {v: {str(y): x} for v, x in yearly.items()}
        for v, months in monthly.items(): entry[v] = {f"{y}-{m:02d}": x for m, x in enumerate(months, 1)}
        if defaults:
            for v, x in DEFAULTS.items(): entry.setdefault(v, {str(y): x})
        s["people"][key] = entry
    who = H.members(h)
    couple, rest = keys[:pair], [(k, p) for k, p in zip(keys[pair:], who[pair:])]
    small, grown = [k for k, p in rest if p["age"] < 18], [(k, p) for k, p in rest if p["age"] >= 18]
    s["marital_units"][name] = {"members": couple}
    for k, _ in rest: s["marital_units"][k] = {"members": [k]}
    s["tax_units"][name] = {"members": couple + small}
    for k, _ in grown: s["tax_units"][k] = {"members": [k]}
    inside = keys if h["one_unit"] else couple + small
    s["spm_units"][name] = {"members": inside}
    if mortgage is not None: s["spm_units"][name]["mortgage_payments"] = {str(y): mortgage}
    elif defaults: s["spm_units"][name]["mortgage_payments"] = {str(y): 0}
    s["families"][name] = {"members": inside}
    for k, _ in grown:
        if k not in inside: s["spm_units"][k] = {"members": [k]}; s["families"][k] = {"members": [k]}
    s["households"][name] = {"members": keys, "state_code": {str(y): "CT"}}
    return keys


def entered(h):
    people, mortgage = H.entries(h)
    return {v for yearly, monthly in people for v in (*yearly, *monthly)} | ({"mortgage_payments"} if mortgage is not None else set())


def run(rows, before=False, defaults=False, names=("ct_ssp_person",), yearly=()):
    """Months of the couple for each home, one simulation for each set of calculated variables that the homes enter."""
    out = [None] * len(rows)
    groups = defaultdict(list)
    for i, h in enumerate(rows): groups[tuple(sorted(v for v in entered(h) | (set(DEFAULTS) | set(UNIT_DEFAULTS) if defaults else set()) if CALCULATED(v)))].append(i)
    for calculated, which in groups.items():
        s = {k: {} for k in ("people", "tax_units", "families", "spm_units", "marital_units", "households")}
        keys = {}
        for i in which:
            if before: place(s, f"n{i}", H.neighbour(i, rows[i]["year"]))
            keys[i] = place(s, f"h{i}", rows[i], defaults)
        year = rows[which[0]]["year"]
        assert all(rows[i]["year"] == year for i in which)
        row = {k: j for j, k in enumerate(s["people"])}
        sim = Simulation(situation=s)
        got = {n: [sim.calculate(n, f"{year}-{m:02d}") for m in range(1, 13)] for n in names}
        unit = {k: j for j, k in enumerate(s["spm_units"])}
        extra = {n: sim.calculate(n, year) for n in yearly}
        for i in which:
            n = 2 if rows[i]["spouse"] else 1
            out[i] = {name: [[round(float(a[row[k]]), 4) for a in got[name]] for k in keys[i]] for name in names}
            out[i]["pair"] = n
            for name in yearly: out[i][name] = round(float(extra[name][unit[f"h{i}"]]), 2)
    run.groups = {" + ".join(k) or "none": len(v) for k, v in groups.items()}
    return out


result = {}
say("ready")
for year in H.YEARS:
    for part, rows in (("ordinary", H.ordinary(year)), ("in care", H.in_care(year))):
        yearly = ("snap",) if year == 2026 else ()
        result[f"{year} {part}"] = run(rows, yearly=yearly)
        say(year, part, len(rows), "calculated variables entered:", run.groups)
        result[f"{year} {part} beside"] = run(rows, before=True)
        if part == "ordinary":
            plain = [i for i, h in enumerate(rows) if not any(m for _, m in H.entries(h)[0])]
            result[f"{year} defaults"] = [plain, run([rows[i] for i in plain], defaults=True)]
        say(year, part, "beside another home, and with the defaults")
rows = [h for _, h, *_ in H.named()]
result["named"], result["named beside"] = run(rows), run(rows, before=True)
one = rows[:14] + H.in_care(2026)[::11]
result["alone"] = [[run([h])[0] for h in one], run(one)]
say("named homes, alone")
result["old named"] = [run([h])[0] for _, h, *_ in H.old_named()]
result["other years"] = [run([h])[0] for _, h, *_ in H.other_years()]
for year in H.HISTORY:
    result[f"history {year}"] = run(H.history(year), names=("ct_ssp_person", "ct_ssp_personal_needs_allowance", "ct_ssp_shelter_allowance"))
    say("history", year, len(result[f"history {year}"]))
json.dump(result, open(OUT, "w"))
say("done")
