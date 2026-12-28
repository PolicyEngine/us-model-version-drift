"""ca_calc.py <core folder> <tree> <out.json> <plain|defaults|alone> <scripts folder>: the model's results for every home, entered in two ways.

"ids" names the parents at home and counts their children. "plain" says nothing about parents. The two ways run apart, and so do the years, and every home of a run enters the same calculated variables (employment_income, is_full_time_student, county; with ids also person_id).
"defaults" stores the default of each plain input that was left out, as the website does. "alone" runs some homes by themselves.
"""
import collections, json, sys, traceback

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import ca_homes as H  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
PERSON = ("medicaid_household_size", "chip_household_size", "medicaid_household_income", "is_medicaid_eligible", "is_chip_fcep_eligible_person", "ca_cchip_eligible", "is_chip_eligible", "medicaid", "chip")
UNIT = ("aca_ptc",)
SAME_FOR_ALL = {"employment_income", "is_full_time_student", "person_id", "county"}
FILL = {"taxable_interest_income": 0, "is_pregnant": False, "own_children_in_household": 0, "parent_1_id": 0, "parent_2_id": 0, "claimed_as_dependent_on_another_return": False, "medicaid_claiming_tax_unit_id": 0}
FILL_UNIT = {"cohabitating_spouses": False, "medicaid_applicant_expects_to_file": False}


def calculated(name):
    v = SYSTEM.variables[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


def check(s):
    """Everybody stands in each kind of group once, and every tax unit has one head."""
    for plural, groups in s.items():
        if plural != "people":
            assert sorted(m for g in groups.values() for m in g["members"]) == sorted(s["people"]), plural
    for unit in s["tax_units"].values():
        roles = collections.Counter(next(iter(s["people"][m]["tax_unit_role_input"].values())) for m in unit["members"])
        assert roles["HEAD"] == 1 and roles["SPOUSE"] <= 1, (unit, roles)


def situation(homes, style):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for h in homes:
        year, tag, p = str(h["year"]), f"h{h['id']}_{style}_", h["people"]
        ids = {n: h["id"] * 10 + i + 1 for i, n in enumerate(p)}
        role = {x: r for t in h["returns"] for r, xs in (("DEPENDENT", t["dependents"]), ("HEAD", t["filers"][:1]), ("SPOUSE", t["filers"][1:])) for x in xs}
        for n, c in p.items():
            v = {"age": c["age"], "employment_income": c["wages"], "is_full_time_student": c["student"], "tax_unit_role_input": role.get(n, "DEPENDENT")}
            if c["interest"]:
                v["taxable_interest_income"] = c["interest"]
            if c["pregnant"]:
                v["is_pregnant"] = True
            if n in h["outside"]:
                v["claimed_as_dependent_on_another_return"] = True
            if style == "ids":
                v["person_id"] = ids[n]
                for i, q in enumerate(c["parents"]):
                    v[f"parent_{i + 1}_id"] = ids[q]
                own = sum(n in p[m]["parents"] for m in p)
                if own:
                    v["own_children_in_household"] = own
            if mode == "defaults":
                v = {**{k: x for k, x in FILL.items() if not calculated(k)}, **v}
            for name in v:
                assert name in SAME_FOR_ALL or not calculated(name), name
            s["people"][tag + n] = {k: {year: x} for k, x in v.items()}
        everyone = [tag + n for n in p]
        for plural in ("families", "spm_units"):
            s[plural][tag] = {"members": everyone}
        s["households"][tag] = {"members": everyone, "state_code": {year: "CA"}, "county": {year: h["county"]}}
        for i, t in enumerate(h["returns"]):
            # A child whom a return elsewhere claims is entered beside the parent at home, with that fact.
            beside = [n for n in h["outside"] if set(p[n]["parents"]) & set(t["filers"])]
            u = {"would_file_taxes_voluntarily": bool(t["filers"])}
            if style == "ids" and len(t["filers"]) == 1 and p[t["filers"][0]]["spouse"]:
                u["cohabitating_spouses"] = True
            if mode == "defaults":
                u = {**FILL_UNIT, **u}
            s["tax_units"][f"{tag}{i}"] = {"members": [tag + x for x in t["filers"] + t["dependents"] + beside], **{k: {year: x} for k, x in u.items()}}
        done = set()
        for n, c in p.items():
            if n not in done:
                pair = [n] + ([c["spouse"]] if c["spouse"] else [])
                done |= set(pair)
                s["marital_units"][tag + n] = {"members": [tag + x for x in pair]}
    return s


def run(homes, style, found):
    year = homes[0]["year"]
    s = situation(homes, style)
    check(s)
    sim = Simulation(situation=s)
    for names, ids in ((PERSON, list(s["people"])), (UNIT, list(s["tax_units"]))):
        for var in names:
            try:
                values = np.asarray(sim.calculate(var, year)).astype(float)
            except Exception:
                print("NO RESULT", style, year, var, traceback.format_exc()[-900:], flush=True)
                failed.add(var)
                values = np.zeros(len(ids))
            assert len(values) == len(ids), (var, len(values), len(ids))
            for key, x in zip(ids, values):
                found[key + "|" + var] = round(float(x), 4)


homes = H.all_homes()
if mode == "alone":
    homes = [h for h in homes if h["group"] == "chosen"] + [h for h in homes if h["group"] == "near"][::120]
groups = collections.defaultdict(list)
for h in homes:
    for style in ("ids", "plain"):
        groups[(style, h["year"], h["id"] if mode == "alone" else 0)].append(h)
found, failed = {}, set()
for (style, *_), some in groups.items():
    run(some, style, found)
json.dump(found, open(out, "w"))
print(mode, len(homes), "homes, each entered two ways, in", len(groups), "runs", "| WITHOUT A RESULT: " + ", ".join(sorted(failed)) if failed else "", flush=True)
