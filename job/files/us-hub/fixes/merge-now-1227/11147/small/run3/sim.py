"""Runs in one version of the model: reads homes.json, writes each home's amounts. sys.argv: tree, core folder, homes.json, out.json, whether the version knows the new entries."""
import json, sys
TREE, CORE, HOMES, OUT, NEW = sys.argv[1:6]
sys.path[:0] = [CORE, TREE]
from collections import defaultdict
from policyengine_us import Simulation

homes, NEW = json.load(open(HOMES)), NEW == "yes"
READ = ["ca_income_tax", "ca_eitc", "ca_yctc", "ca_renter_credit", "ca_amt", "ca_exemptions", "ca_amt_exemption", "ca_cdcc", "ca_amti", "ca_deductions"]
DEFAULTS = {"ca_separate_return": "NOT_ENTERED", "ca_federal_agi_adjustment": 0, "ca_schedule_e_investment_interest_adjustment": 0}


def situation(some, y, before=False, defaults=False):
    s = {k: {} for k in ("people", "tax_units", "spm_units", "families", "marital_units", "households")}
    def put(n, h):
        ids = []
        for i, p in enumerate(h["people"]):
            q = f"{n}_{i}"; ids.append(q)
            s["people"][q] = {k: {y: v} for k, v in p.items() if k not in ("spouse", "child")}
            s["people"][q].setdefault("employment_income", {y: 0})
            s["people"][q].setdefault("rent", {y: 0})   # rent has a formula, so everybody enters it
        entries = {**h["tu"], **({**(DEFAULTS if defaults else {}), **h["new"]} if NEW else {})}
        s["tax_units"][n] = {"members": ids, **{k: {y: v} for k, v in entries.items()}}
        for e in ("spm_units", "families"): s[e][n] = {"members": ids}
        couple = [q for q, p in zip(ids, h["people"]) if not p.get("child")]
        s["marital_units"][n] = {"members": couple}
        for q in ids:
            if q not in couple: s["marital_units"][q] = {"members": [q]}
        s["households"][n] = {"members": ids, "state_code": {y: "CA"}}
    for h in some:
        if before:  # another household that itemizes on a separate return with recalculated income
            put(f"b{h['id']}", dict(people=[dict(age=45, employment_income=310000, real_estate_taxes=9000), dict(age=4, child=True)], tu={}, new={"ca_separate_return": "PARTNER_ITEMIZES", "ca_federal_agi_adjustment": 1500}))
        put(f"h{h['id']}", h)
    return s


def amounts(some, y, **how):
    s = situation(some, y, **how); sim = Simulation(situation=s); names = list(s["tax_units"]); out = {}
    got = {v: [float(x) for x in sim.calculate(v, y)] for v in READ}
    status = [str(getattr(x, "name", x)) for x in sim.calculate("filing_status", y, decode_enums=True)]
    for i, n in enumerate(names):
        if n[0] == "h": out[n[1:]] = {**{v: got[v][i] for v in READ}, "filing_status": status[i]}
    return out


groups = defaultdict(list)
for h in homes:   # one simulation for each year and each set of entries (policyengine-core#810)
    keys = {k for p in h["people"] for k in p} | set(h["tu"]) | (set(h["new"]) if NEW else set())
    groups[h["year"], tuple(sorted(keys - {"age", "employment_income", "spouse", "child", "rent", "real_estate_taxes"}))].append(h)
result = {"together": {}, "second household first": {}, "alone": {}, "defaults entered": {}}
print(len(groups), "groups", flush=True)
for (y, keys), some in groups.items():
    result["together"].update(amounts(some, y)); result["second household first"].update(amounts(some, y, before=True))
    if NEW: result["defaults entered"].update(amounts(some, y, defaults=True))
for h in homes[::15]: result["alone"].update(amounts([h], h["year"]))
json.dump(result, open(OUT, "w"))
