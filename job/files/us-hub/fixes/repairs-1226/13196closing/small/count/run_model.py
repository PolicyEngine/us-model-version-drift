"""Runs one tree of the model on the made-up homes. argv: core, tree, label (main or new), out file."""
import json
import os
import sys
import time

core, tree, label, out, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
os.chdir(tree)
import homes as H  # noqa: E402
import numpy as np  # noqa: E402

import policyengine_core  # noqa: E402
import policyengine_us  # noqa: E402
from policyengine_us import Simulation  # noqa: E402

print(label, policyengine_us.__file__, policyengine_core.__file__, flush=True)
Y = 2026
O, S = "2026-10", "2026-09"


def situation(homes, extra=False, year=False):
    sit = {k: {} for k in ("people", "tax_units", "spm_units", "families", "marital_units", "households")}
    marital = homes[0]["marital"]
    sept = homes[0]["sept"]
    if extra:
        homes = [*homes, dict(set=0, enrolled=False, entries="unit", care="none", marital=marital, partner_entry=False, sept=sept, truth={"p", "c1"},
                              people=[H.person("p", "parent", 40, ["g", "away5"]), H.person("q", "aunt", 38, ["g", "away5"], own_return=True), H.person("c1", "child", 9, ["p", "away1"])])]
    for n, home in enumerate(homes):
        ps = home["people"]
        name = {p["key"]: f"h{n}_{p['key']}" for p in ps}
        pid = {p["key"]: 100 * n + i + 1 for i, p in enumerate(ps)}
        away = {f"away{k}": 100 * n + 80 + k for k in range(1, 10)}
        away["g"] = pid.get("g", 100 * n + 90)
        num = {**away, **pid}
        e = home["entries"]
        for p in ps:
            k = p["key"]
            q = {"age": {Y: p["age"]}, "person_id": {Y: pid[k]}, "ssi": {S: p["ssi"], O: p["ssi"]}, "unemployment_compensation" if p["kind"] != "child" else "social_security_survivors": {Y: 12 * p["unearned"]}}
            if sept:
                if p["entered9"]:
                    q["tanf_gross_earned_income"] = {S: p["wages9"], O: p["wages"]}
                else:
                    q["tanf_gross_earned_income"] = {O: p["wages"]}
                q["de_tanf_earned_income_disregard_month"] = {S: p["month"] or 0}
            else:
                q["employment_income_before_lsr"] = {Y: 12 * p["wages"]}
            if p["school"]:
                q["is_in_secondary_school"] = {Y: True}
                if p["school"] == "part" and label != "main":
                    q["de_tanf_meets_student_rule"] = {S: False, O: False}
            own = [c for c in ps if k in c["parents"]]
            if e == "ids":
                q["parent_1_id"], q["parent_2_id"] = ({Y: num[x]} for x in p["parents"]) if len(p["parents"]) == 2 else ({Y: 0}, {Y: 0})
            elif e == "one id" and p["kind"] == "child" and p["parents"][0] in pid:
                q["parent_1_id"] = {Y: num[p["parents"][0]]}
            elif e == "counts":
                q["own_children_in_household"] = {Y: len(own)}
            elif e == "one count" and k == "p":
                q["own_children_in_household"] = {Y: len(own)}
            if home["partner_entry"] and k == "q" and not p["spouse"] and p["kind"] != "aunt":
                q["is_unmarried_partner_of_household_head"] = {Y: True}
            if home["care"] == "each":
                q["pre_subsidy_childcare_expenses"] = {Y: float(p["charge"])}
            if e == "unit" and label != "main":
                q["de_tanf_is_assistance_unit_member"] = {m: int(k in home["truth"]) for m in (S, O)}
            sit["people"][name[k]] = q
        every = list(name.values())
        unit = {"members": every, "takes_up_snap_if_eligible": {Y: False}} if year else {"members": every}
        unit["is_tanf_enrolled"] = {"2026-12" if year else S: home["enrolled"]}
        unit["childcare_expenses"] = {Y: round(12 * float(sum(p["paid"] for p in ps)), 2)}
        if e == "unit" and label != "main":
            unit["de_tanf_unit_is_unsettled"] = {S: 0, O: 0}
        sit["spm_units"][f"h{n}"] = unit
        sit["families"][f"h{n}"] = {"members": every}
        sit["households"][f"h{n}"] = {"members": every, "state_code": {Y: "DE"}}
        main = [p["key"] for p in ps if not p["own_return"]]
        sit["tax_units"][f"h{n}_t"] = {"members": [name[k] for k in main]}
        for p in ps:
            if p["own_return"]:
                sit["tax_units"][f"h{n}_t{p['key']}"] = {"members": [name[p["key"]]]}
            if p["spouse"] and p["key"] == "q":
                continue
            pair = [name[p["key"]], *([name["q"]] if p["spouse"] else [])]
            sit["marital_units"][f"h{n}_m{p['key']}"] = {"members": pair}
    if not marital:
        del sit["marital_units"]
    return sit


def main():
    t0 = time.time()
    homes = H.all_draws()
    for h in homes:
        if h["entries"] == "unit":
            units = H.lawful_unit(h)
            if units is None:
                h["entries"] = "none"
            else:
                h["truth"] = units
    result = {"grant": [None] * len(homes), "size": [None] * len(homes), "month": [None] * len(homes)}
    if label != "main":
        result["beside"] = [None] * len(homes)
    groups = {}
    for i, h in enumerate(homes):
        groups.setdefault((h["set"], h["marital"], h["entries"] == "unit"), []).append(i)
    for key, idx in groups.items():
        for a in range(0, len(idx), 1500):
            part = idx[a : a + 1500]
            sim = Simulation(situation=situation([homes[i] for i in part]))
            grant = sim.calculate("de_tanf", O)
            size = sim.calculate("spm_unit_size", Y) if label == "main" else sim.calculate("de_tanf_assistance_unit_size", O)
            for i, g, s in zip(part, np.asarray(grant), np.asarray(size)):
                result["grant"][i], result["size"][i] = round(float(g), 2), int(s)
            if label != "main":
                sim = Simulation(situation=situation([homes[i] for i in part], extra=True))
                grant = np.asarray(sim.calculate("de_tanf", O))
                assert len(grant) == len(part) + 1 and grant[-1] == 324, grant[-1]
                for i, g in zip(part, grant):
                    result["beside"][i] = round(float(g), 2)
            del sim
        print(label, key, len(idx), f"{time.time() - t0:.0f} s", flush=True)
    hs = H.all_head_start()
    result["head_start"] = []
    for a in range(0, len(hs), 1500):
        part = hs[a : a + 1500]
        sim = Simulation(situation=situation(part, year=True))
        flag = np.asarray(sim.calculate("is_head_start_categorically_eligible", Y))
        starts = np.cumsum([0] + [len(h["people"]) for h in part])[:-1]
        result["head_start"] += [bool(x) for x in flag[starts]]
        dec = np.asarray(sim.calculate("de_tanf", "2026-12"))
        result.setdefault("december", []).extend(round(float(x), 2) for x in dec)
        del sim
    print(label, "head start", len(hs), f"{time.time() - t0:.0f} s", flush=True)
    json.dump(result, open(out, "w"))


main()
