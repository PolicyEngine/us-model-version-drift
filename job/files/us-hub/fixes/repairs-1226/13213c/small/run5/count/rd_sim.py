"""TEA and SNAP of one version of the model: rd_sim.py <core> <tree> <homes.json> <out.npz>. With a fifth word "early": 2013 to 2020."""
import json, sys
sys.path[:0] = sys.argv[1:3]
import numpy as np
from policyengine_us import Simulation

YEAR = 2024


def entries(p, i, months, school, y):
    e = {"age": {str(y): p["age"]}, "person_id": {str(y): i + 1}}
    for variable, key in (("parent_1_id", "id1"), ("parent_2_id", "id2"), ("own_children_in_household", "own"), ("child_support_received", "support"), ("bank_account_assets", "assets")):
        if p.get(key): e[variable] = {str(y): p[key]}
    if months:
        w = p["months"]; pupil = p["age"] < 18 and p["k12"]
        e["employment_income_before_lsr"] = {str(y): round(sum(w), 2)}
        e["tanf_gross_earned_income"] = {f"{y}-{m + 1:02d}": w[m] for m in range(12)}
        e["snap_earned_income_person"] = {f"{y}-{m + 1:02d}": 0 if pupil else w[m] for m in range(12)}
    elif p["wages"]: e["employment_income_before_lsr"] = {str(y): round(p["wages"] * 12, 2)}
    if school: e["is_in_k12_school"] = {str(y): bool(5 <= p["age"] < 18 and p["k12"])}
    if p.get("cofa"): e["immigration_status"] = {str(y): "COFA_RESIDENT"}; e["years_since_us_entry"] = {str(y): 1}
    return e


def situation(homes, y, settled):
    school = any(p["age"] < 18 and not p["k12"] for f in homes for p in f["people"]); s = {k: {} for k in ("people", "tax_units", "marital_units", "families", "spm_units", "households")}
    for h, f in enumerate(homes):
        names = [f"p{h}_{i}" for i in range(len(f["people"]))]
        for i, p in enumerate(f["people"]):
            s["people"][names[i]] = entries(p, i, f["by_month"], school, y)
            if settled: s["people"][names[i]]["ar_tea_may_be_unshown_child"] = {f"{y}-{m + 1:02d}": False for m in range(12)}
        for key, sets in (("tax_units", f["returns"]), ("marital_units", f["marital"])):
            for u, who in enumerate(sets): s[key][f"{key[0]}{h}_{u}"] = {"members": [names[i] for i in who]}
        s["families"][f"f{h}"] = {"members": names}; s["spm_units"][f"s{h}"] = {"members": names}; s["households"][f"h{h}"] = {"members": names, "state_code": {str(y): "AR"}}
    return s


homes = json.load(open(sys.argv[3]))
if len(sys.argv) > 5 and sys.argv[5] == "grandparents":
    got = {}
    for who, one, other in (("52 and 50", 52, 50), ("61 and 50", 61, 50)):
        for saved in (0, 2250, 2900, 3000, 3000.01, 3250.01):
            for month in ("2014-01", "2014-12", "2015-01", "2015-06", "2015-10", "2017-10", "2019-07", "2020-01", "2020-12", "2021-01"):
                y = month[:4]; e = lambda **k: {a: {y: b} for a, b in k.items()}
                s = {"people": {"a": e(age=one, person_id=1), "b": e(age=other, person_id=2, bank_account_assets=saved), "c": e(age=6, person_id=3, parent_1_id=91, parent_2_id=92)}, "tax_units": {"t": {"members": ["a", "b", "c"]}}, "marital_units": {"m": {"members": ["a", "b"]}, "n": {"members": ["c"]}}, "families": {"f": {"members": ["a", "b", "c"]}}, "spm_units": {"s": {"members": ["a", "b", "c"]}}, "households": {"h": {"members": ["a", "b", "c"], "state_code": {y: "AR"}}}}
                try: x = Simulation(situation=s); got[f"{who}, the second has {saved} | {month}"] = [round(float(x.calculate(v, month)[0])) for v in ("ar_tea", "snap")]
                except Exception as z: got[f"{who}, the second has {saved} | {month}"] = "STOPS " + " ".join(str(z).split())[:90]
    json.dump(got, open(sys.argv[4], "w")); sys.exit()
if len(sys.argv) > 5:  # which answers come in the years 2013 to 2020
    got = {}
    for f in homes:
        for y in range(2013, 2021):
            for v in ("ar_tea", "is_snap_resource_excluded_person", "snap_countable_resources", "meets_snap_categorical_eligibility", "meets_snap_asset_test", "snap_unearned_income", "is_snap_eligible", "snap", "school_meal_tier", "free_school_meals"):
                try: got[f"{f['kind']} | {y} | {v}"] = str(np.asarray(Simulation(situation=situation([f], y, False)).calculate(v, f"{y}-07" if v[:6] not in ("school", "free_s") else y)).tolist())
                except Exception as e: got[f"{f['kind']} | {y} | {v}"] = "STOPS " + " ".join(str(e).split())[:140]
    json.dump(got, open(sys.argv[4], "w")); sys.exit()
out = np.zeros((2, len(homes), 12)); blocks = {}
for i, f in enumerate(homes): blocks.setdefault((f["by_month"], any(p["age"] < 18 and not p["k12"] for p in f["people"]), any(p.get("not_hers") for p in f["people"])), []).append(i)
for (_, _, settled), rows in blocks.items():
    sim = Simulation(situation=situation([homes[i] for i in rows], YEAR, settled and "ar_tea_may_be_unshown_child" in __import__("policyengine_us").CountryTaxBenefitSystem().variables))
    for v, name in enumerate(("ar_tea", "snap")):
        for m in range(12): out[v, rows, m] = np.asarray(sim.calculate(name, f"{YEAR}-{m + 1:02d}")).astype(float)
np.savez(sys.argv[4], out=out)
