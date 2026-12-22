"""Exact comparison of the values record.py saved before and after. Reads only its own pickles."""
import glob, os, pickle, sys
import numpy as np

OUT = "/w/us-hub/fixes/deeming-speed-1221/ws/out"
cases = people = compared = arrays = stored = 0
bad, only_old, only_new, errors, nonzero = [], {}, {}, [], {}
for path in sorted(glob.glob(f"{OUT}/values-base.pkl")):
    other = path.replace("values-base", "values-new")
    if not os.path.exists(other):
        print("missing", other)
        continue
    old, new = pickle.load(open(path, "rb")), pickle.load(open(other, "rb"))
    print("cases before", len(old), "after", len(new), "in one only", sorted(old.keys() ^ new.keys()))
    for label in sorted(old.keys() & new.keys()):
        a, b = old[label], new[label]
        if "error" in a or "error" in b:
            errors.append((label, a.get("error", "ok"), b.get("error", "ok")))
            continue
        cases += 1
        assert a["values"].keys() == b["values"].keys()
        for name, x in a["values"].items():
            y = b["values"][name]
            arrays += 1
            compared += x.size
            if x.dtype != y.dtype or x.tobytes() != y.tobytes():
                bad.append((label, name, int(np.sum(x != y))))
            elif "@" not in name and x.dtype.kind in "fbi":
                nonzero[name] = nonzero.get(name, 0) + int(np.count_nonzero(x))
        for key, value in a["stored"].items():
            if key not in b["stored"]:
                only_old[key[0]] = only_old.get(key[0], 0) + 1
            else:
                stored += 1
                if b["stored"][key] != value:
                    bad.append((label, "stored " + " ".join(key)))
        for key in b["stored"].keys() - a["stored"].keys():
            only_new[key[0]] = only_new.get(key[0], 0) + 1
print("cases", cases, "arrays", arrays, "values", compared, "stored arrays compared", stored)
print("DIFFERENT", len(bad), bad[:40])
print("errors", errors)
print("stored only before", sorted(only_old.items()))
print("stored only after", sorted(only_new.items()))
print("true or nonzero values in the compared outputs, before the change:")
for name, count in sorted(nonzero.items()):
    print("   ", name, count, "" if count else "  <-- NEVER REACHED")
sys.exit(bool(bad) or bool(errors))
