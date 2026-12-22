"""Compare two folders values.py wrote: same files, keys, dtypes, shapes and bytes."""

import os

import numpy as np



def folder(path):
    print(path, len(os.listdir(path)), "cases")
    found = {}
    for name in sorted(os.listdir(path)):
        found |= dict(np.load(f"{path}/{name}"))
    return found


a, b = folder(os.environ["A"]), folder(os.environ["B"])
left, right = set(a), set(b)
print("keys", len(left), len(right), "only in A", len(left - right), "only in B", len(right - left))
for key in sorted(left ^ right)[:40]:
    print("  ", "A" if key in left else "B", key)
different, values, asked = [], 0, 0
for key in sorted(left & right):
    x, y = a[key], b[key]
    values += x.size
    asked += key.startswith("asked|")
    if x.dtype != y.dtype or x.shape != y.shape or x.tobytes() != y.tobytes():
        different.append((key, x, y))
print("arrays compared", len(left & right), "values", values, "asked arrays", asked)
print("different", len(different))
for item in different[:40]:
    print("  ", *item)
nonzero = {}
for key in a:
    if key.startswith("asked|"):
        _, case, variable = key.split("|")
        nonzero[variable] = nonzero.get(variable, 0) + bool(np.any(a[key] != 0))
print("cases with a nonzero value, by variable:", nonzero)
