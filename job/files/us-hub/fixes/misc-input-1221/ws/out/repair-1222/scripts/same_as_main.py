"""Compare the changed tree with the results saved from main: the new input absent, then zero."""
import os
import re

import numpy as np

source = open("/w/us-hub/fixes/misc-input-1221/ws/out/scripts/diff.py").read()
source, n = re.subn(r"\n\nmain\(\)\n$", "\n", source)
assert n == 1
os.environ["DIFF_YEARS"] = "2017,2018,2024,2026"
# diff.py finds its saved results from its own path.
d = {"__file__": "/w/us-hub/fixes/misc-input-1221/ws/out/scripts/diff.py", "__name__": "diff"}
exec(compile(source, "diff.py", "exec"), d)
units = d["filers"]()
print(len(units), "filers", sum(len(u["adults"]) + len(u["kids"]) for u in units), "people")
total = 0
for year in d["YEARS"]:
    saved = dict(np.load(os.path.join(d["OUT"], f"main_{year}.npz")))
    for new in (None, "zero"):
        values, failed, _ = d["run"](units, year, new)
        diff = d["differing"](saved, values)
        only = sorted(set(values) ^ set(saved))
        total += len(diff) + len(failed)
        print(f"SAME {year} input {new or 'absent'}: {len(diff)} of {len(set(values) & set(saved))} arrays differ; only in one tree: {only}", flush=True)
        for key, (a, b) in list(diff.items())[:15]:
            print("   ", key, np.flatnonzero(a != b)[:5], a[a != b][:3], b[a != b][:3])
print("TOTAL DIFFERENCES", total)
