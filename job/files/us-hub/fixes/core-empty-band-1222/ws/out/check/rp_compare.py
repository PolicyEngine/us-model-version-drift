"""Compare two files that rp_values.py wrote."""
import collections, itertools, sys
same = collections.Counter(); differ = collections.Counter(); raised = collections.Counter(); shown = []
for a, b in itertools.zip_longest(open(sys.argv[1]), open(sys.argv[2])):
    a, b = a or "", b or ""
    w = (a or b).split()
    key = " ".join(w[:3]) if w[0] == "TREE" else "RANDOM" + (" files that share minus infinity" if int(w[4]) > 1 else "")
    if a == b:
        same[key] += 1
        raised[key] += " ValueError " in a
    else:
        x, y = a.strip().split(" | "), b.strip().split(" | ")
        if key.startswith("RANDOM") and len(x) == len(y) > 1 and x[:-1] == y[:-1] and "MarginalRateTaxScale" in x[0]:
            # Only the last part differs: what adding this scale to an empty one gives.
            levels = [float(t) for t in x[1].strip("[]").split(", ")]
            key += ", adding a scale that has a threshold below 0 and one at 0" if 0 in levels and levels[0] < 0 else ", adding another scale"
        elif key.endswith("minus infinity") and "duplicate threshold -inf in brackets" in b: key += ", which now raise"
        elif "has duplicate threshold" in a and "has duplicate threshold" in b: key += ", where both raise the error but name different pairs"
        differ[key] += 1
        if len(shown) < 6 or (key == "RANDOM" and len(shown) < 14): shown.append((a.strip()[:420], b.strip()[:420]))
for key in sorted(same | differ):
    print(f"{key}: same {same[key]} (both raise {raised[key]}), differ {differ[key]}")
for a, b in shown: print("  main  ", a, "\n  change", b)
