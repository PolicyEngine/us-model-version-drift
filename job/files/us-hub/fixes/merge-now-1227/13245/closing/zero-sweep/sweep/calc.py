"""One version of the model: the named households one by one, then the made-up families batch by batch, one calculation at a time."""
import json, sys, time
from families import batches
from named import HOMES
from policyengine_us import Simulation
import policyengine_us

MONTHLY = {"is_in_foster_care", "ssi"}


def situation(homes):
    s = {k: {} for k in ("people", "tax_units", "families", "spm_units", "households")}
    entered = [h["marital"] is not None for h in homes]
    assert all(entered) or not any(entered)
    if entered[0]:
        s["marital_units"] = {}
    for n, h in enumerate(homes):
        name = lambda w: f"h{n}_{w}"
        for w, x in h["people"].items():
            s["people"][name(w)] = {k: v if isinstance(v, dict) else {"2026-01" if k in MONTHLY else "2026": v / 12 if k == "ssi" else v} for k, v in x.items()}
        for key, groups in (("tax_units", h["returns"]), ("families", h["units"]), ("spm_units", h["units"])):
            for k, g in enumerate(groups):
                s[key][f"h{n}_{key}_{k}"] = {"members": [name(w) for w in g]}
        for k, (g, state) in enumerate(h["places"]):
            place = {"members": [name(w) for w in g], "state_code": {"2026": state}}
            if state == "VA":
                place["county_str"] = {"2026": "ARLINGTON_COUNTY_VA"}
            s["households"][f"h{n}_home_{k}"] = place
        if h.get("rent"):
            s["people"][name("filer")]["pre_subsidy_rent"] = {"2026": 18_000}
            s["spm_units"][f"h{n}_spm_units_0"]["receives_housing_assistance"] = {"2026": True}
            s["households"][f"h{n}_home_0"]["bedrooms"] = {"2026": 2}
        if entered[0]:
            paired = [w for m in h["marital"] for w in m]
            for k, m in enumerate([*h["marital"], *([w] for w in h["people"] if w not in paired)]):
                s["marital_units"][f"h{n}_pair_{k}"] = {"members": [name(w) for w in m]}
    return s


def grants(homes):
    sim = Simulation(situation=situation(homes))
    got, out, at = [float(x) for x in sim.calculate("va_tanf", "2026-01")], [], 0
    for h in homes:
        out.append(sum(got[at:at + len(h["units"])])); at += len(h["units"])
    assert at == len(got)
    return out, sim


def variants(h):
    """As entered, with the child's link to the parent who served, and with one own child reported by that parent."""
    yield "as entered", h
    if h["vet"]:
        vet, child = h["people"][h["vet"]], h["people"][h["child"]]
        slot = "parent_2_id" if "parent_1_id" in child else "parent_1_id"
        yield "link", {**h, "people": {**h["people"], h["child"]: {**child, slot: vet["person_id"]}}}
        yield "count", {**h, "people": {**h["people"], h["vet"]: {**vet, "own_children_in_household": vet.get("own_children_in_household", 0) + 1}}}


start, result = time.time(), {"file": policyengine_us.__file__, "named": {}, "snap": {}, "families": []}
for h in HOMES:
    for label, x in variants(h):
        try:
            out, sim = grants([x])
        except Exception as error:
            if not h.get("rent"):
                raise
            print(h["key"], "stopped:", repr(error)[:300], flush=True)
            result["named"][f"{h['key']} {label}"] = float("nan")
            continue
        result["named"][f"{h['key']} {label}"] = out[0]
        if h["snap"] and label == "as entered":
            result["snap"][h["key"]] = {v: float(sim.calculate(v, "2026")[0]) for v in ("va_tanf", "snap", "housing_assistance", "household_net_income")}
print("named households done", round(time.time() - start), "s", flush=True)
for marital, flags, homes in batches(int(sys.argv[2])):
    result["families"].append(grants(homes)[0])
    print("batch", marital, flags, len(homes), round(time.time() - start), "s", flush=True)
json.dump(result, open(sys.argv[1], "w"))
