"""For each home whose two answers differ: which blank inputs, filled with their defaults again, bring the old answer back.

explain.py AFTER_CHECKOUT KEEP_FOLDER ONLY OUT.json SECONDS
Runs with the changed checkout. It asks only for the cells that differ. `causes` is a smallest set of inputs that, entered with
their defaults, gives every differing cell its old value; `alone` says what each of them moves by itself."""
import json, random, sys, time
from copy import deepcopy
from pathlib import Path

root, keep, only, out, budget = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4]), float(sys.argv[5])
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(root))
import compare
import numpy as np
from policyengine_api import country
from policyengine_api.services import household_calculation_service as service

assert Path(service.__file__).resolve().is_relative_to(root)
calculator = service.HouseholdCalculationService(country_provider=lambda: country.COUNTRIES, cache=object())
options = service.HouseholdCalculationOptions(add_missing=True)
END = time.time() + budget


class TimeUp(Exception):
    pass


def cells(household):
    """Every value of an answer by entity group, entity, variable and period."""
    return {(plural, one, name, period): value for plural, group in household.items() if isinstance(group, dict)
            for one, entity in group.items() if isinstance(entity, dict)
            for name, values in entity.items() if isinstance(values, dict) for period, value in values.items()}


def same(a, b):
    return next(compare.differences(a, b), None) is None


def explain(code, home, before, after, known):
    prepared = calculator.prepare_household_calculation(code, home, {}, options=options)
    old, new = cells(before["household"]), cells(after["household"])
    moved = [cell for cell in old.keys() | new.keys() if cell not in old or cell not in new or not same(old[cell], new[cell])]
    restored = sorted(cell for cell in moved if cell in prepared.omitted_inputs)
    asked = sorted(cell for cell in moved if cell not in prepared.omitted_inputs and cell in old and cell in new)
    row = {"moved": len(moved), "restored": [[*cell, old.get(cell, "absent"), new.get(cell, "absent")] for cell in restored][:60], "restored_count": len(restored),
           "one_side_only": [cell for cell in moved if cell not in old or cell not in new][:20], "asked_count": len(asked), "asked": sorted({cell[2] for cell in asked})}
    if not asked:
        return row
    base = prepared.household_json; count = [0]; memo = {}

    def answer(filled, want):
        key = (frozenset(filled), len(want))
        if key in memo:
            return memo[key]
        if time.time() > END:
            raise TimeUp
        names = {cell[2] for cell in want}; household = {}
        for plural, group in base.items():
            if not isinstance(group, dict):
                household[plural] = deepcopy(group); continue
            household[plural] = {one: {name: deepcopy(values) for name, values in entity.items()
                                       if name in names or not (isinstance(values, dict) and all(v is None for v in values.values()))} for one, entity in group.items()}
        for (plural, one, name, period), default in prepared.omitted_inputs.items():
            if name in filled:
                household[plural][one][name] = {period: default}
        count[0] += 1
        got = cells(prepared.country.calculate(household, {}, **prepared.spm_options()).household)
        memo[key] = {cell: got.get(cell) for cell in want}
        return memo[key]

    everything = sorted({cell[2] for cell in prepared.omitted_inputs})
    start = time.time(); blank = answer((), asked); row["seconds_each"] = round(time.time() - start, 1)
    full = answer(everything, asked)
    row["blank_not_as_after"] = [[*c, new[c], blank[c]] for c in asked if not same(blank[c], new[c])][:20]
    row["filled_not_as_before"] = [[*c, old[c], full[c]] for c in asked if not same(full[c], old[c])][:20]
    goal = [c for c in asked if not same(full[c], blank[c])]
    row["goal_count"] = len(goal)
    if not goal:
        return row

    def enough(filled):
        got = answer(filled, asked)
        return all(same(got[c], full[c]) for c in goal)

    def smallest(ground, changed, pool):
        if changed and enough(ground):
            return []
        if len(pool) == 1:
            return pool
        half = len(pool) // 2; one, two = pool[:half], pool[half:]
        second = smallest(ground + one, True, two)
        return smallest(ground + second, bool(second), one) + second

    try:
        mine = [name for name in sorted(known) if name in everything]
        causes = smallest([], False, mine if mine and enough(mine) else everything)
        row["causes"] = causes; known.update(causes)
        row["alone"] = {}
        for name in causes:
            got = answer([name], asked)
            hit = [c for c in asked if not same(got[c], blank[c])]
            row["alone"][name] = {"cells": len(hit), "default": next(d for c, d in prepared.omitted_inputs.items() if c[2] == name),
                                  "examples": [[*c, blank[c], got[c]] for c in hit][:12]}
    except TimeUp:
        row["time_up"] = True
    row["calculations"] = count[0]
    return row


rows = {}
for side in ("before", "after"):
    with (keep / f"{side}.jsonl").open() as stream:
        for line in stream:
            row = json.loads(line); rows.setdefault(json.dumps(row["case"], sort_keys=True), {})[side] = row
found, known = [], set()
for year in ("2026", "2027"):
    for index, (code, label, home) in enumerate(compare.homes(year)):
        if not compare.wanted(only, year, code):
            continue
        case = {"year": year, "country": code, "home": label}
        pair = rows[json.dumps(case, sort_keys=True)]
        if any("answer" not in pair[side] for side in ("before", "after")) or same(pair["before"]["answer"], pair["after"]["answer"]):
            continue
        if label == "Minnesota fees":
            compare.add_fees(home, country.COUNTRIES[code].metadata, year)
        try:
            row = explain(code, home, pair["before"]["answer"], pair["after"]["answer"], known)
        except TimeUp:
            row = {"time_up": True}
        except Exception as error:
            row = {"error": f"{type(error).__name__}: {error}"[:600]}
        found.append({"case": case, **row}); out.write_text(json.dumps(found, default=str))
        print(case, {k: row.get(k) for k in ("moved", "restored_count", "asked_count", "goal_count", "causes", "calculations", "seconds_each", "error", "time_up")}, flush=True)
