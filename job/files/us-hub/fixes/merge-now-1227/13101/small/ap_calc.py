"""ap_calc.py <core folder> <tree> <out.json> <main|old|new> <plain|pairs|defaults|single> <here>: the model's answers for the made-up homes.

main can't take the two new statuses, so there every such person is entered as UNDOCUMENTED. plain: homes with the same kinds of entries share a run. pairs: another home before each home.
defaults: everybody has the defaults of the plain inputs entered, as on the website. single: a part of the homes, each alone in a run. Homes that enter different calculated variables never share a run.
"""
import collections
import json
import sys

core, tree, out, which, mode, here = sys.argv[1:7]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import ap_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
FILL = [K.PERMIT, K.DAYS, "ak_nonimmigrant_status_allows_us_domicile", "is_pregnant", "receives_medicaid", "has_esi", "medicare_quarters_of_coverage", "is_disabled", "is_blind", "years_since_us_entry", "takes_up_medicaid_if_eligible", "takes_up_chip_if_eligible", "ca_medi_cal_pregnancy_coverage"]
PERSON = ["is_medicaid_eligible", "is_chip_eligible", "is_basic_health_program_eligible", "wa_apple_health_expansion_eligible", "wa_apple_health_kids_eligible", "or_healthier_oregon_eligible", "medicaid", "chip", "wa_apple_health_cost_if_enrolled", "or_healthier_oregon_cost", "wa_cascade_care_savings_member_amount", "is_medicare_eligible"]
HOME = ["aca_ptc", "co_omnisalud", "wa_cascade_care_savings", "snap", "household_net_income", "healthcare_benefit_value"]


def calculated(name):
    v = SYSTEM.variables[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


def people(h):
    found = K.stand_in(h) if which == "main" else h["people"]
    found = {n: {("employment_income_before_lsr" if k == "pay" else k): v for k, v in p.items()} for n, p in found.items()}
    for p in found.values():
        assert not [k for k in p if calculated(k) and k != "employment_income_before_lsr"], p
        if mode == "defaults":
            for name in FILL:
                if name in SYSTEM.variables and not calculated(name):
                    p.setdefault(name, SYSTEM.variables[name].default_value)
    return found


NEIGHBOURS = {y: [
    {"year": y, "state": "CA", "people": {"a": K.person("ASYLUM_APPLICANT", 35, 20000, permit=False), "c": K.person("ASYLUM_APPLICANT", 15, permit=False)}},
    {"year": y, "state": "NY", "people": {"a": K.person("ASYLUM_APPLICANT", 70, permit=False)}},
    {"year": y, "state": "PA", "people": {"a": K.person("CITIZEN", 38, 28000), "c": K.person("ASYLUM_APPLICANT", 14, permit=False, days=180)}},
    {"year": y, "state": "WA", "people": {"a": K.person("NONIMMIGRANT", 30, 26000, permit=True), "c": K.person("CITIZEN", 4)}},
] for y in (2025, 2026, 2027)}


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        year, tag, entered = str(h["year"]), f"h{n}_", people(h)
        s["people"].update({tag + name: {k: {year: v} for k, v in p.items()} for name, p in entered.items()})
        everyone = [tag + p for p in entered]
        s["families"][tag] = {"members": everyone}
        s["spm_units"][tag] = {"members": everyone}
        s["households"][tag] = {"members": everyone, "state_code": {year: h["state"]}}
        s["tax_units"][tag] = {"members": everyone, "tax_unit_is_filer": {year: True}}
        premium = h["slcsp_main" if which == "main" else "slcsp"]
        if premium:
            s["tax_units"][tag]["slcsp"] = {f"{year}-{m:02d}": premium / 12 for m in range(1, 13)}
        adults = 2 if h.get("couple") else 1
        for i, members in enumerate([everyone[:adults], *[[p] for p in everyone[adults:]]]):
            s["marital_units"][f"{tag}m{i}"] = {"members": members}
    return s


def run(homes, take):
    try:
        year = homes[0]["year"]
        sim = Simulation(situation=situation(homes))
        starts = np.cumsum([0, *[len(h["people"]) for h in homes]])
        col = {n: np.asarray(sim.calculate(n, year)).astype(float) for n in PERSON + HOME}
        assert all(len(col[n]) == starts[-1] for n in PERSON), {n: len(col[n]) for n in PERSON}
        assert all(len(col[n]) == len(homes) for n in HOME), {n: len(col[n]) for n in HOME}
        return [{"people": {p: {n: round(float(col[n][starts[i] + j]), 2) for n in PERSON} for j, p in enumerate(homes[i]["people"])}, **{n: round(float(col[n][i]), 2) for n in HOME}} for i in take]
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:300]}"] * len(take)


homes = K.all_homes()
found, count = {}, 0
if mode == "single":
    homes = [h for h in homes if h["kind"] == "named"] + [h for h in homes if h["kind"] not in ("named", "older status")][::16]
    for h in homes:
        found[h["id"]] = run([h], [0])[0]
        count += 1
else:
    groups = collections.defaultdict(list)
    for h in homes:
        groups[h["year"], bool(h["slcsp"])].append(h)
    for k in sorted(groups):
        batch, take = groups[k], range(len(groups[k]))
        if mode == "pairs":
            batch = [x for i, h in enumerate(groups[k]) for x in ({**NEIGHBOURS[k[0]][i % 4], "slcsp": K.A if k[1] else None, "slcsp_main": K.A if k[1] else None}, h)]
            take = range(1, len(batch), 2)
        for h, value in zip(groups[k], run(batch, take), strict=True):
            found[h["id"]] = value
        count += 1
        print(k, len(groups[k]), flush=True)
json.dump(found, open(out, "w"))
print(which, mode, len(homes), "homes in", count, "runs", flush=True)
