"""ne_calc.py <core folder> <tree> <out.json> <plain|pairs|defaults|entries> <here>: the model's answers.

plain: homes of one year share a run and enter no calculated variable but the three roles, which everybody enters. pairs: another household before each home.
defaults: everybody has the plain inputs of the rules entered with their defaults, as on the website. entries: 130 homes of 2025 (and the older years) beside one return that enters a calculated variable,
once through the household description and once set on the finished simulation, where the engine stores the default for everybody else.
"""
import json
import sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import ne_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
READ = [*K.OUTPUT.values(), "state_income_tax", "household_net_income", "ctc_value"]
DEFAULTS = {K.CLAIMED: False, K.EXCEPTION: False, "is_full_time_student": False, "has_tin": True, K.PENSION: 0, K.WAGE: 0}
ENTRIES = {  # the variable, the value that the return enters, everybody else's stored value
    "tax_unit_size": 1, "head_spouse_count": 1, "ctc_value": 0, "ctc": 0, "refundable_ctc": 0, "filing_status": "SINGLE", "tax_unit_is_joint": False, "tax_unit_married": False,
    "is_tax_unit_dependent": False, "is_tax_unit_head": True, "is_tax_unit_spouse": False,
    "claimable_as_dependent_on_another_return": False, "ne_claimable_for_federal_child_or_dependent_credit": False, "tax_unit_dependents": 0, "exemptions_count": 1,
    "non_refundable_ctc": 0, "ctc_individual_maximum": 0, "is_tax_unit_head_or_spouse": True, "head_spouse_count_not_dependent_elsewhere": 1, "adjusted_gross_income": 30000}


def situation(homes, year, without=None, entry=None):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        names = []
        for i, p in enumerate(h["people"]):
            values = {k: v for k, v in p.items() if k != without}
            if mode == "defaults":
                values = {**DEFAULTS, **values}
            s["people"][f"h{n}_{i}"] = {k: {str(year): v} for k, v in values.items()}
            names.append(f"h{n}_{i}")
        for group in ("families", "tax_units", "spm_units"):
            s[group][f"h{n}"] = {"members": names}
        s["households"][f"h{n}"] = {"members": names, "state_code": {str(year): h["state"]}}
        if h["status"] == "separate" and without != "filing_status":
            s["tax_units"][f"h{n}"]["filing_status"] = {str(year): "SEPARATE"}
        adults = [x for x, p in zip(names, h["people"]) if K.role(p) != "dependent"]
        for i, members in enumerate([adults, *[[x] for x in names if x not in adults]]):
            s["marital_units"][f"h{n}m{i}"] = {"members": members}
    if entry:
        name, value = entry
        where = s["people"]["h0_0"] if SYSTEM.variables[name].entity.key == "person" else s["tax_units"]["h0"]
        where[name] = {str(year): value}
    return s


def answers(sim, homes, year):
    columns = {}
    for name in READ:
        try:
            v = np.asarray(sim.calculate(name, year)).astype(float)
            assert len(v) == len(homes)
            columns[name] = [round(float(x), 2) for x in v]
        except Exception as error:  # a stop is a result here
            columns[name] = [f"STOP {type(error).__name__}: {str(error)[:160]}"] * len(homes)
    return [{n: c[i] for n, c in columns.items()} for i in range(len(homes))]


homes, found = K.all_homes(), {}
if mode != "entries":
    for year in sorted({h["year"] for h in homes}):
        group = [h for h in homes if h["year"] == year]
        batch = [x for i, h in enumerate(group) for x in (K.neighbour(h["state"], year, i), h)] if mode == "pairs" else group
        # Nebraska's separate return enters a filing status, so it has a run of its own
        for separate in (False, True):
            some = [h for h in group if (h["status"] == "separate") == separate]
            if not some:
                continue
            batch = [x for i, h in enumerate(some) for x in (K.neighbour(h["state"], year, i), h)] if mode == "pairs" and not separate else some
            got = answers(Simulation(situation=situation(batch, year)), batch, year)
            for h, value in zip(some, got[1::2] if mode == "pairs" and not separate else got, strict=True):
                found[h["id"]] = value
else:
    for year in (2025, 2017):
        some = [h for h in homes if h["year"] == year and h["group"] == "named" and h["status"] != "separate"]
        some += [h for h in homes if h["year"] == year and h["group"] == "random" and h["state"] == "NE"][:70] + [h for h in homes if h["year"] == year and h["group"] == "random" and h["state"] == "IN"][:20] + [h for h in homes if h["year"] == year and h["group"] == "random" and h["state"] == "MA"][:20]
        batch = [K.neighbour("NE", year), *some]
        for name, value in ENTRIES.items():
            for route in ("description", "array"):
                # a person's role is left out for everybody else, as when nobody entered it
                without = name if name in ("is_tax_unit_dependent", "is_tax_unit_head", "is_tax_unit_spouse") else None
                try:
                    if route == "description":
                        sim = Simulation(situation=situation(batch, year, without, (name, value)))
                    else:
                        sim = Simulation(situation=situation(batch, year, without))
                        holder = sim.get_holder(name)
                        stored = holder.default_array()
                        if hasattr(stored, "decode_to_str"):
                            stored = stored.decode_to_str().astype(object)
                        stored = np.array(stored, copy=True)
                        stored[0] = value
                        sim.set_input(name, year, stored)
                    got = answers(sim, batch, year)
                except Exception as error:
                    got = [{n: f"STOP {type(error).__name__}: {str(error)[:160]}" for n in READ}] * len(batch)
                for h, v in zip(some, got[1:], strict=True):
                    found[f"{name} | {route} | {h['id']}"] = v
json.dump(found, open(out, "w"))
print(mode, len(found), "answers", flush=True)
