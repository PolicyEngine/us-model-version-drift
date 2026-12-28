"""amounts.py <tree> <core> <out.json> <year>...: Georgia's grant of each home in one version of the model, times twelve (March). Homes with the same set of entered calculated variables run together; then again with another home before each; a few alone."""
import json, os, sys
TREE, CORE, OUT, *YEARS = sys.argv[1:]
sys.path[:0] = [CORE, TREE, os.path.dirname(os.path.abspath(__file__))]
os.chdir(TREE)
from homes import draw
from policyengine_us import Simulation
import policyengine_us, policyengine_core, numpy as np
assert policyengine_us.__file__.startswith(TREE), policyengine_us.__file__
H = draw()
def situation(homes, year):
    S = {k: {} for k in ("people", "tax_units", "marital_units", "families", "spm_units", "households")}
    pid = 0
    for h, home in enumerate(homes):
        ids = {}
        for p in home["people"]:
            pid += 1; ids[p["n"]] = pid
        names = {}; main_return = []; couple = []
        for p in home["people"]:
            n = f"h{h}_{p['n']}"; names[p["n"]] = n
            role = "HEAD" if p.get("head") or p.get("files") else "SPOUSE" if p.get("spouse") else "DEPENDENT"
            e = dict(age=p["age"], person_id=ids[p["n"]], tax_unit_role_input=role, employment_income_before_lsr=round(p["pay"] * 12, 2))
            e["claimed_as_dependent_on_another_return"] = bool(p.get("files") or p.get("claimed"))
            e["is_full_time_student"] = bool(p.get("ft"))
            e["own_children_in_household"] = p.get("count", 0)
            pa = p.get("parents", []) if p.get("ids") else []
            for k, q in enumerate(pa[:p.get("ids", 0)], 1): e[f"parent_{k}_id"] = ids[q]
            if home["flag"]: e["ga_tanf_lives_with_both_parents"] = bool(p.get("both"))
            if home["how"] == "C" and p.get("bill"): e["pre_subsidy_childcare_expenses"] = round(p["bill"] * 12, 2)
            S["people"][n] = {k: {str(year): v} for k, v in e.items()}
            if p.get("files"): S["tax_units"][f"own{h}"] = {"members": [n]}
            else: main_return.append(n)
            (couple.append(n) if p.get("spouse") or p.get("head") and any(x.get("spouse") for x in home["people"]) else S["marital_units"].update({f"m_{n}": {"members": [n]}}))
        if couple: S["marital_units"][f"m{h}"] = {"members": couple}
        S["tax_units"][f"t{h}"] = {"members": main_return}
        everyone = list(names.values())
        S["families"][f"f{h}"] = {"members": everyone}
        unit = {"members": everyone, "is_tanf_enrolled": {f"{year}-03": True}}
        if home["how"] == "C": unit["child_care_subsidies"] = {str(year): 0}
        else: unit["childcare_expenses"] = {str(year): round(sum(p.get("bill", 0) for p in home["people"]) * 12, 2)}
        S["spm_units"][f"s{h}"] = unit
        S["households"][f"h{h}"] = {"members": everyone, "state_code": {str(year): "GA"}}
    return S
def grant(homes, year):
    sim = Simulation(situation=situation(homes, year))
    return (np.asarray(sim.calculate("ga_tanf", f"{year}-03"), dtype=float) * 12).round(2).tolist()
groups = {}
for home in H: groups.setdefault((home["flag"], home["how"]), []).append(home)
R = {"core": policyengine_core.__file__.split("core-")[-1].split("/")[0]}
for year in YEARS:
    one, beside = {}, {}
    for key, homes in groups.items():
        for home, x in zip(homes, grant(homes, year)): one[home["i"]] = x
        n = len(homes); pairs = [q for k, home in enumerate(homes) for q in (homes[(k * 7 + 3) % n], home)]
        for home, x in zip(homes, grant(pairs, year)[1::2]): beside[home["i"]] = x
        print(year, key, n, "homes", flush=True)
    alone = {}
    for home in [h for h in H if h["i"] % 97 == 5 or h["kind"].startswith("example")]: alone[home["i"]] = grant([home], year)[0]
    R[year] = {"one": one, "beside": beside, "alone": alone}
json.dump(R, open(OUT, "w"))
