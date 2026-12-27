"""The grants of round bb's homes with one version of the model. argv: the version's folder, the homes, the output."""
import json, re, sys
repo, homes_file, out = sys.argv[1:4]
import numpy as np
import policyengine_us
from policyengine_us import Simulation, CountryTaxBenefitSystem
assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
known = CountryTaxBenefitSystem().variables; MONTHS = [f"2026-{m:02d}" for m in range(1, 13)]; homes = json.load(open(homes_file)); groups, result = {}, {}
for i, h in enumerate(homes): groups.setdefault((h["group"].split(",")[0], tuple(sorted(h["rows"][0])), tuple(sorted(h["unit"]))), []).append(i)
def put(name, v):
    if v == "January": return {m: i == 0 for i, m in enumerate(MONTHS)}
    if v == "after January": return {m: i > 0 for i, m in enumerate(MONTHS)}
    return {m: v for m in MONTHS} if name in ("ssi", "receives_ssi", "is_tanf_enrolled", "wa_tanf_is_new_applicant") else {"2026": v}
for key, mine in groups.items():
    for start in range(0, len(mine), 500):
        group = mine[start:start + 500]; s = {p: {} for p in ("people", "tax_units", "marital_units", "spm_units", "families", "households")}; first = 0
        for j, i in enumerate(group):
            h = homes[i]; names = [f"h{j}p{x}" for x in range(len(h["rows"]))]
            for name, row in zip(names, h["rows"]):
                row = {k: (v + first if k in ("person_id", "parent_1_id", "parent_2_id") and v else v) for k, v in row.items() if k in known}; s["people"][name] = {k: put(k, v) for k, v in row.items()}
            first += len(names); paired = {x for w in h["wed"] for x in w}; units = [*h["wed"], *[[x] for x in range(len(names)) if x not in paired]]
            for u, w in enumerate(units): s["marital_units"][f"h{j}m{u}"] = {"members": [names[x] for x in w]}
            alone = [x for x, r in enumerate(h["rows"]) if not r["is_tax_unit_dependent"]]; first_filers = next((w for w in h["wed"] if alone[0] in w), [alone[0]]); others = [x for x in alone if x not in first_filers]
            s["tax_units"][f"h{j}t0"] = {"members": [names[x] for x in range(len(names)) if x not in others]}
            for x in others: s["tax_units"][f"h{j}t{x}"] = {"members": [names[x]]}
            s["spm_units"][f"h{j}spm"] = {"members": names, **{k: put(k, v) for k, v in h["unit"].items() if k in known}}; s["families"][f"h{j}fam"] = {"members": names}; s["households"][f"h{j}hh"] = {"members": names, "state_code": {"2026": "WA"}}
        sim = Simulation(situation=s); units = [int(re.match(r"h(\d+)", str(x))[1]) for x in sim.populations["spm_unit"].ids]; months = (1, 11)
        got = {g: {m: np.asarray(sim.calculate(g, f"2026-{m:02d}"), float) for m in months} for g in ("wa_tanf", "wa_sfa")}
        if "wa_tanf_assistance_unit_size" in known: got["wa_tanf_assistance_unit_size"] = {m: np.asarray(sim.calculate("wa_tanf_assistance_unit_size", f"2026-{m:02d}"), float) for m in months}
        for k, j in enumerate(units): result[group[j]] = {**{str(m): round(float(got["wa_tanf"][m][k] + got["wa_sfa"][m][k]), 2) for m in months}, **({"size": int(got["wa_tanf_assistance_unit_size"][11][k])} if "wa_tanf_assistance_unit_size" in got else {})}
    print(key[0], len(mine), flush=True)
json.dump([result[i] for i in range(len(homes))], open(out, "w"))
