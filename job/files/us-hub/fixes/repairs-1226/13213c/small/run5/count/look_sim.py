"""TEA and SNAP by month from one version of the model: look_sim.py <core> <tree> <homes.json> <out.npz>"""
import json, sys
sys.path[:0] = sys.argv[1:3]
import numpy as np
from policyengine_us import CountryTaxBenefitSystem, Simulation

FLAG = "ar_tea_may_be_unshown_child"
has_flag = FLAG in CountryTaxBenefitSystem().variables
homes = json.load(open(sys.argv[3])); out = np.zeros((2, len(homes), 12)); two = np.zeros(len(homes)); parts = {}
for i, f in enumerate(homes): parts.setdefault((f["year"], f["settled"]), []).append(i)
for (year, settled), rows in parts.items():
    y = str(year); s = {k: {} for k in ("people", "tax_units", "marital_units", "families", "spm_units", "households")}
    for h in rows:
        f = homes[h]; names = [f"p{h}_{j}" for j in range(len(f["people"]))]
        for j, p in enumerate(f["people"]):
            e = {"age": {y: p["age"]}, "person_id": {y: j + 1}, "is_in_k12_school": {y: bool(5 <= p["age"] < 18 and p["school"])}}
            for name, value in (("parent_1_id", p["ids"][0]), ("parent_2_id", p["ids"][1]), ("own_children_in_household", p["own"]), ("bank_account_assets", p["saved"]), ("employment_income_before_lsr", round(p["wages"] * 12, 2))):
                if value: e[name] = {y: value}
            if p.get("ssi"): e["receives_ssi"] = {y: True}
            if p.get("cofa"): e["immigration_status"] = {y: "COFA_RESIDENT"}; e["years_since_us_entry"] = {y: 1}
            if settled and has_flag: e[FLAG] = {f"{y}-{m:02d}": False for m in range(1, 13)}
            s["people"][names[j]] = e
        for key, groups in (("tax_units", f["returns"]), ("marital_units", f["marital"])):
            for u, who in enumerate(groups): s[key][f"{key[0]}{h}_{u}"] = {"members": [names[j] for j in who]}
        s["families"][f"f{h}"] = {"members": names}; s["spm_units"][f"s{h}"] = {"members": names}; s["households"][f"h{h}"] = {"members": names, "state_code": {y: f["state"]}}
    sim = Simulation(situation=s)
    if has_flag: two[rows] = np.asarray(sim.calculate("ar_tea_has_other_family", y))
    for v, name in enumerate(("tanf" if False else "ar_tea", "snap")):
        for m in range(12): out[v, rows, m] = np.asarray(sim.calculate(name, f"{y}-{m + 1:02d}")).astype(float)
np.savez(sys.argv[4], out=out, two=two)
