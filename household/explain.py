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
END = time.time() + budget


# The inputs that the US model moves after construction, each with the entry that it comes from.
MOVED = {"employment_income_before_lsr": "employment_income", "self_employment_income_before_lsr": "self_employment_income",
         "sstb_self_employment_income_before_lsr": "sstb_self_employment_income", "weekly_hours_worked_before_lsr": "weekly_hours_worked",
         "long_term_capital_gains_before_response": "long_term_capital_gains"}


class TimeUp(Exception):
    pass


# The trial: list what the model moved as an input too, as policyengine-us does on its main line (_sync_input_variables).
LISTED = [False]
KIND = type(country.COUNTRIES["us"]); MAKE = KIND._create_simulation


def make_listed(self, *args, **kwargs):
    simulation, system = MAKE(self, *args, **kwargs)
    if LISTED[0]:
        held = simulation.get_input_variables(include_computed_variables=False)
        simulation.input_variables = list(dict.fromkeys([*simulation.input_variables, *held]))
    return simulation, system


KIND._create_simulation = make_listed


def cells(household):
    """Every value of an answer by entity group, entity, variable and period."""
    return {(plural, one, name, period): value for plural, group in household.items() if isinstance(group, dict)
            for one, entity in group.items() if isinstance(entity, dict)
            for name, values in entity.items() if isinstance(values, dict) for period, value in values.items()}


def same(a, b):
    return next(compare.differences(a, b), None) is None


def three_groups(prepared, old, new):
    """1: the five moved inputs. 2: every other blank input that shows another value. 3: everything else."""
    found = {"1": {}, "2": {}, "3": {}}
    for cell in sorted(old.keys() | new.keys(), key=str):
        if cell in old and cell in new and same(old[cell], new[cell]):
            continue
        plural, one, name, period = cell; blank = cell in prepared.omitted_inputs
        group = "1" if blank and name in MOVED else "2" if blank else "3"
        row = found[group].setdefault(name, {"cells": 0, "sides": [0, 0], "types": {}, "as_entered": 0, "examples": []})
        row["cells"] += 1; row["sides"][0] += cell in old; row["sides"][1] += cell in new
        types = " > ".join(type(side.get(cell)).__name__ if not isinstance(side.get(cell), list) else "list of " + "/".join(sorted({type(x).__name__ for x in side[cell]})) for side in (old, new))
        row["types"][types] = row["types"].get(types, 0) + 1
        source = (plural, one, MOVED.get(name), period)
        row["as_entered"] += cell in new and source in new and new[source] == new[cell]
        if len(row["examples"]) < 3:
            row["examples"].append([one, period, old.get(cell, "absent"), new.get(cell, "absent"), prepared.omitted_inputs.get(cell)])
    return found


def explain(code, home, extra, before, after, known, row):
    policy = extra.get("policy", {})
    options = service.HouseholdCalculationOptions(add_missing=True, spm=extra.get("spm"), spm_requested="spm" in extra)
    prepared = calculator.prepare_household_calculation(code, home, policy, options=options)
    old, new = cells(before["household"]), cells(after["household"])
    moved = [cell for cell in old.keys() | new.keys() if cell not in old or cell not in new or not same(old[cell], new[cell])]
    restored = sorted(cell for cell in moved if cell in prepared.omitted_inputs)
    asked = sorted(cell for cell in moved if cell not in prepared.omitted_inputs and cell in old and cell in new)
    row.update({"moved": len(moved), "restored": [[*cell, old.get(cell, "absent"), new.get(cell, "absent")] for cell in restored][:60], "restored_count": len(restored),
           "groups": three_groups(prepared, old, new), "one_side_only": [cell for cell in moved if cell not in old or cell not in new][:20], "asked_count": len(asked), "asked": sorted({cell[2] for cell in asked})})
    if not asked:
        return row
    base = prepared.household_json; count = [0]; memo = {}

    def answer(filled, want):
        key = (frozenset(filled), len(want), LISTED[0])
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
        got = cells(prepared.country.calculate(household, policy, **prepared.spm_options()).household)
        memo[key] = {cell: got.get(cell) for cell in want}
        return memo[key]

    everything = sorted({cell[2] for cell in prepared.omitted_inputs})
    start = time.time(); blank = answer((), asked); row["seconds_each"] = round(time.time() - start, 1)
    full = answer(everything, asked)
    row["blank_not_as_after"] = [[*c, new[c], blank[c]] for c in asked if not same(blank[c], new[c])][:20]
    row["filled_not_as_before"] = [[*c, old[c], full[c]] for c in asked if not same(full[c], old[c])][:20]
    LISTED[0] = True
    try:
        listed = answer((), asked)
    finally:
        LISTED[0] = False
    row["trial"] = {"as_before": sum(same(listed[c], old[c]) for c in asked), "as_after": sum(same(listed[c], new[c]) for c in asked),
                    "marginal": [[*c, old[c], new[c], listed[c]] for c in asked if "marginal" in c[2] or "cliff" in c[2]][:14],
                    "not_as_before": [[*c, old[c], new[c], listed[c]] for c in asked if not same(listed[c], old[c])][:14]}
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
found, known, grouped = [], set(), []
for case, home, extra, _ in compare.cases(only, lambda code: country.COUNTRIES[code].metadata):
        code = case["country"]
        pair = rows[json.dumps(case, sort_keys=True)]
        if any("answer" not in pair[side] for side in ("before", "after")) or same(pair["before"]["answer"], pair["after"]["answer"]):
            continue
        row = {}
        try:
            explain(code, home, extra, pair["before"]["answer"], pair["after"]["answer"], known, row)
        except TimeUp:
            row["time_up"] = True
        except Exception as error:
            row["error"] = f"{type(error).__name__}: {error}"[:600]
        grouped.append({"case": case, "groups": row.pop("groups", None)}); (out.parent / "groups.json").write_text(json.dumps(grouped, default=str))
        found.append({"case": case, **row}); out.write_text(json.dumps(found, default=str))
        print(case, {k: row.get(k) for k in ("moved", "restored_count", "asked_count", "goal_count", "causes", "calculations", "seconds_each", "error", "time_up", "trial")}, flush=True)
