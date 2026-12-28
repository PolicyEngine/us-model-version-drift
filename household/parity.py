"""parity.py KEEP OUT.jsonl: the API's answers against the simulation service's, cell by cell, for the code before and after.
"before" in a row is the API's cell and "after" the service's. An undefined number counts as the text "NaN" (a known difference)."""
import collections, json, math, statistics, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare

MISSING = compare.MISSING
keep, out = Path(sys.argv[1]), Path(sys.argv[2])


def names_nan(value):
    if isinstance(value, float) and math.isnan(value):
        return "NaN"
    if isinstance(value, dict):
        return {key: names_nan(one) for key, one in value.items()}
    return [names_nan(one) for one in value] if isinstance(value, list) else value


def as_the_staging_test(a, b):
    """The rule of the API's own staging test (_same_value in its live_household_calculations.py)."""
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(map(as_the_staging_test, a, b))
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, int | float) and isinstance(b, int | float):
        return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-6)
    return a == b


def read(name):
    return [json.loads(line) for line in (keep / name).open()]


with out.open("w") as stream:
    # The last two: only one of the two services is live yet.
    for left_name, right_name in (("before", "sim-before"), ("after", "sim-after"), ("sim-before", "sim-after"), ("after", "sim-before"), ("before", "sim-after")):
        pair = f"{left_name} | {right_name}"; equal = 0; kinds = collections.Counter(); homes = close = 0; seconds = ([], [])
        for left, right in zip(read(f"{left_name}.jsonl"), read(f"{right_name}.jsonl"), strict=True):
            assert left["case"] == right["case"]; homes += 1
            found = []; far = []
            if "answer" in left and "answer" in right:
                a, b = ({key: names_nan(side["answer"][key]) for key in ("household", "warnings", "spm_provenance")} for side in (left, right))
                found = list(compare.differences(a, b)); equal += not found; far = [row for row in found if MISSING in row[2:] or not as_the_staging_test(row[2], row[3])]; close += not far
                seconds[0].append(left["seconds"]); seconds[1].append(right["seconds"])
                cells = sum(len(one) for group in a["household"].values() if isinstance(group, dict) for one in group.values())
            else:
                cells = 0
            for row in found:
                kind, path, *_ = row; kinds[(kind, path[3] if len(path) > 3 else ".".join(map(str, path)))] += 1
                print(json.dumps({"pair": pair, **left["case"], "row": compare.describe_row(row)}), file=stream)
            print(json.dumps({"pair": pair, **left["case"], "summary": True, "cells": cells, "differences": len(found), "by_the_staging_test": len(far), "seconds": [left["seconds"], right["seconds"]],
                              "errors": [left.get("error"), right.get("error")]}), file=stream)
            print(pair, "|", left["case"]["year"], left["case"]["home"], "|", cells, "variables |", len(found), "differences |", len(far), "by the staging test's rule |", left.get("error", "")[:300], right.get("error", "")[:300])
        print("==", pair, "| homes", homes, "| the same in every cell", equal, "| by the staging test's rule", close, "| median seconds", *(f"{statistics.median(x):.2f}" if x else "-" for x in seconds), "| kinds", kinds.most_common(25))
