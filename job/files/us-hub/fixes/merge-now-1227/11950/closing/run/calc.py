"""calc.py <checkout> <drawn students> <results>: the model's results for the drawn homes. Homes that enter the same calculated variables share a run."""
import collections, json, os, sys

core, tree, homes, out = sys.argv[1:5]
sys.path[:0] = [core, tree]
os.chdir(tree)
from policyengine_us import Simulation
from rule_status import filing_status

YEARS = ("2024", "2026")
both = lambda v: {y: v for y in YEARS}
groups = collections.defaultdict(list)
for home in json.load(open(homes)):
    groups[home["index"] is not None, home["status_entered"]].append(home)
result = {}
for (with_index, with_status), members in sorted(groups.items()):
    s = {k: {} for k in ("people", "tax_units", "households", "marital_units", "spm_units", "families")}
    names = []
    for home in members:
        n = home["number"]
        units, places = collections.defaultdict(list), collections.defaultdict(list)
        for p in home["people"]:
            name = f"p{p['id']}"
            e = {"person_id": {"2026": p["id"]}, "age": both(p["age"]), "is_tax_unit_head": both(p["role"] == "head"), "is_tax_unit_spouse": both(p["role"] == "spouse"),
                 "is_tax_unit_dependent": both(p["role"] == "dependent")}
            for slot, i in enumerate(p["parents"], 1):
                e[f"parent_{slot}_id"] = {"2026": i}
            if p["relation"] == "student":
                names.append((n, name))
                e |= {"employment_income": both(home["wage"]), "is_full_time_college_student": {"2026": True}, "cost_of_attending_college": {"2026": 20_000}}
                if home["count"]:
                    e["own_children_in_household"] = {"2026": home["count"]}
            if p["relation"] == "other parent":
                e["employment_income"] = both(40_000)
            if with_index:
                e["pell_grant_sai"] = {"2026": 8_000 if p["relation"] == "student" else 0}
            if p["relation"] == "mother":
                e["is_parent_of_filer_or_spouse"] = both(True)
            if p["relation"] == "unrelated" and home["related_flag"]:
                e["is_related_to_head_or_spouse"] = both(False)
            s["people"][name] = e
            units[p["unit"]].append(name)
            places[p["home"]].append(name)
            if p["role"] != "spouse":
                s["marital_units"][f"m{p['id']}"] = {"members": [name]}
            else:
                s["marital_units"][f"m{home['people'][0]['id']}"]["members"].append(name)
        for u, who in units.items():
            s["tax_units"][f"t{n}_{u}"] = {"members": who}
            if with_status:
                s["tax_units"][f"t{n}_{u}"]["filing_status"] = both(filing_status(home) if u == 0 else "HEAD_OF_HOUSEHOLD")
        for h, who in places.items():
            s["households"][f"h{n}_{h}"] = {"members": who, "state_code": both(home["state"])}
            s["spm_units"][f"s{n}_{h}"] = {"members": who}
            s["families"][f"f{n}_{h}"] = {"members": who}
    sim = Simulation(situation=s)
    order = {name: i for i, name in enumerate(s["people"])}
    read = {v: sim.calculate(v, "2026") for v in ("pell_grant", "pell_grant_head_contribution", "pell_grant_max_fpg_percent_limit", "pell_grant_min_fpg_percent_limit")}
    agi = sim.calculate("adjusted_gross_income", "2026", map_to="person")
    fpg = sim.calculate("tax_unit_fpg", "2024", map_to="person")
    status = sim.calculate("filing_status", "2026")
    status = status.decode_to_str() if hasattr(status, "decode_to_str") else status
    units = {name: i for i, name in enumerate(s["tax_units"])}
    for n, name in names:
        i = order[name]
        result[n] = {**{v: round(float(a[i]), 4) for v, a in read.items()}, "agi": float(agi[i]), "fpg": float(fpg[i]), "status": str(status[units[f"t{n}_0"]])}
    print("group: index entered", with_index, "| filing status entered", with_status, "|", len(members), "homes", flush=True)
json.dump(result, open(out, "w"))
