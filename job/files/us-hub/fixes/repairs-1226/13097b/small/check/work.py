"""Runs hand.py and made.py in one tree and keeps the amounts on the runner."""
import json
import os
import pathlib
import sys
import time

sys.path.insert(0, os.environ["PROBEDIR"])
import hand  # noqa: E402
import made  # noqa: E402
from policyengine_us import Simulation  # noqa: E402

NAME = sys.argv[1]
SMALL = NAME == "joined"


def run(groups, year, reads):
    """groups: [(key, state, {label: fields}, [labels of a couple])]. Returns {variable: {key: {label: value}}}."""
    s = dict(people={}, tax_units={}, marital_units={}, households={}, families={}, spm_units={})
    order, last = [], 0
    for key, state, people, couple in groups:
        members = []
        for label, fields in people.items():
            fields = dict(fields)
            for name in ("person_id", "parent_1_id", "parent_2_id"):
                if fields.get(name):
                    fields[name] += last
            s["people"][f"p{key}_{label}"] = {k: v if isinstance(v, dict) else {year: v} for k, v in fields.items()}
            members.append(f"p{key}_{label}")
            order.append((str(key), label))
        last += 10
        for unit in ("tax_units", "families", "spm_units"):
            s[unit][f"{unit}{key}"] = dict(members=members)
        s["households"][f"h{key}"] = dict(members=members, state_code={year: state})
        pair = [f"p{key}_{label}" for label in couple]
        if pair:
            s["marital_units"][f"m{key}"] = dict(members=pair)
        for m in members:
            if m not in pair:
                s["marital_units"][f"m_{m}"] = dict(members=[m])
    sim, out = Simulation(situation=s), {}
    for variable in reads:
        entity = sim.tax_benefit_system.variables[variable].entity.key
        values = sim.calculate(variable, year, map_to="person") if entity != "person" else sim.calculate(variable, year)
        got = out.setdefault(variable, {})
        for (key, label), value in zip(order, values):
            got.setdefault(key, {})[label] = float(value)
    return out


result = {}
for year in sorted({h["year"] for h in hand.HAND}):
    some = [(i, h["state"], h["people"], h["couple"]) for i, h in enumerate(hand.HAND) if h["year"] == year]
    reads = sorted({v for h in hand.HAND if h["year"] == year for v, _, _ in h["reads"]})
    if year < 2026:
        reads = ["ssi"]
    result[f"hand{year}"] = run(some, year, reads)
print(NAME, "hand households done", flush=True)
if NAME != "joined":
    groups = {}
    for i, h in enumerate(made.homes()):
        people = {}
        n = 0
        for j, p in enumerate(h["parents"]):
            n += 1
            people[f"a{j}"] = {k: v for k, v in dict(age=41 + j, person_id=n, employment_income=p["wages"] * 12 / 100, taxable_private_pension_income=p["pension"] * 12 / 100, rental_income=p["rent"] * 12 / 100,
                                                      child_support_expense=p["pays"] * 12 / 100, qualified_dividend_income=p["dividends"] * 12 / 100).items() if v}
        for j, c in enumerate(h["children"]):
            n += 1
            d = dict(age=c["age"], person_id=n, parent_1_id=1, child_support_received=(c["absent"] + c["home"]) * 12 / 100)
            if len(h["parents"]) == 2:
                d["parent_2_id"] = 2
            if h["kind"].startswith("student"):
                d["is_full_time_student"] = True
                if c["ids"] == 2:
                    d["parent_2_id"] = 9
            if c["disabled"]:
                d["is_blind" if c["blind"] else "meets_ssi_disability_criteria"] = True
            people[f"k{j}"] = d
        kind = "law" if not h["kind"].startswith("same") else "209b" if "209" in h["kind"] else "same"
        groups.setdefault(kind, []).append((i, h["state"], people, [f"a{j}" for j in range(2)] if len(h["parents"]) == 2 else []))
    READS = {"law": ["ssi"], "209b": [hand.MN, hand.OPT, hand.IN], "same": ["ssi", hand.MN, hand.OPT, hand.IN, "is_medicaid_eligible", "snap", "household_net_income"]}
    for kind, some in groups.items():
        start = time.time()
        result[kind] = run(some, 2026, READS[kind])
        print(NAME, kind, len(some), "homes", round(time.time() - start), "s", flush=True)
pathlib.Path(f"/tmp/amounts-{NAME}.json").write_text(json.dumps(result))
