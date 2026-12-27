"""one_tree.py <folder with policyengine_us> <output> : every made-up household and the named ones, one simulation at a time."""
import json, pathlib, sys

sys.path[:0] = [sys.argv[1], str(pathlib.Path(__file__).resolve().parent)]
import homes as g
import hand
import numpy as np
import policyengine_us
from policyengine_us import Simulation

assert policyengine_us.__file__.startswith(sys.argv[1]), policyengine_us.__file__
out = {"sweep": [], "named": []}


def months(year, value=True):
    return {f"{year}-{m:02d}": value for m in range(1, 13)}


def home(year, people, units=None, **household):
    names = [f"p{i}" for i in range(len(people))]
    units = units or [[0], [1]]
    s = {"people": {n: {k: v if isinstance(v, dict) else {year: v} for k, v in p.items()} for n, p in zip(names, people)}}
    for kind in ("marital_units", "tax_units"):
        s[kind] = {f"{kind}{i}": {"members": [names[j] for j in u]} for i, u in enumerate(units)}
    for kind in ("families", "spm_units"):
        s[kind] = {f"{kind}0": {"members": names}}
    s["households"] = {"home": {"members": names, "state_code": {year: "MN"}, **{k: {year: v} for k, v in household.items()}}}
    return s


def named():
    ss = "social_security_retirement"
    fed = ("ssi_lives_in_another_persons_household", "ssi_receives_shelter_from_others_in_household", "ssi_others_pay_all_meals")
    away = ("ssi_lives_in_medical_treatment_facility", "ssi_medicaid_pays_majority_of_care")
    for y, month in ((2027, 1048), (2027, 1049), (2027, 1050), (2027, 1075), (2026, 1015)):
        people = [{"age": 78, **{f: months(y) for f in away}}, {"age": 73, ss: 12 * month}, {"age": 35}]
        yield f"homeless, spouse in a facility, adult; at home ${month} of Social Security", y, home(y, people, [[0, 1], [2]], is_homeless=True)
    for y in (2018, 2019, 2024, 2025, 2026, 2027):
        for homeless in (True, False):
            family = home(y, [{"age": 40, "own_children_in_household": 1}, {"age": 10, "is_blind": True}], [[0, 1]], is_homeless=homeless)
            yield f"{'homeless' if homeless else 'housed'} blind child of 10 with a parent of 40", y, family | {"marital_units": {"a": {"members": ["p0"]}, "b": {"members": ["p1"]}}}
    fee = "mn_msa_uses_representative_payee"; guard = "mn_msa_has_guardian"
    for y in (2024, 2025, 2026, 2027):
        for fees in ((), (fee,), (guard,), (fee, guard)):
            old = {"age": 73, **{f: months(y) for f in fees}}
            yield f"guest and a host of 35, fees {fees}", y, home(y, [old, {"age": 35}])
            each = {2024: 261, 2025: 267.5, 2026: 274, 2027: 245.5}[y]  # main is right at these
            yield f"two guests with ${each} each and a host of 39, fees {fees}", y, home(y, [{**old, "age": 76, ss: 12 * each}, {**old, "age": 75, ss: 12 * each}, {"age": 39}], [[0, 1], [2]])
    for y, year_ss in ((2021, 2214), (2024, 4548), (2025, 4694), (2026, 4854), (2027, 4642)):
        for entry in (None, "COUPLE_LIVING_WITH_OTHERS_PRE_1994", "COUPLE_LIVING_WITH_OTHERS"):
            p = {"age": 76, ss: year_ss, **{f: months(y) for f in fed}, **({"mn_msa_living_arrangement": months(y, entry)} if entry else {})}
            yield f"couple in another person's household, ${year_ss} a year each, entry {entry}", y, home(y, [p, p], [[0, 1]])


for name, year, s in named():
    sim = Simulation(situation=s)
    aid = [round(float(a), 2) for a in sim.calculate("mn_msa_person", year)]
    out["named"].append([name, year, round(sum(aid), 2), aid, [round(float(a), 2) for a in sim.calculate("ssi", year)]])
for e in range(9):
    for y in g.YEARS:
        hs = hand.homes_of(y, e)
        if not hs:
            continue
        sim = Simulation(situation=g.situation(hs, y, e in (1, 3, 5, 7)))
        assert np.allclose(sim.calculate("age", y), [f["age"] for _, people in hs for _, f in people])
        out["sweep"].append([y, e, [round(float(a), 2) for a in sim.calculate("mn_msa_person", y)], [round(float(a), 2) for a in sim.calculate("ssi", y)]])
    print("group", e, "done", flush=True)
pathlib.Path(sys.argv[2]).write_text(json.dumps(out))
