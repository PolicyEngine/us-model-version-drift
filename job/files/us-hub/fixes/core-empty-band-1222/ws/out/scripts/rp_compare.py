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
        differ[key] += 1
        if len(shown) < 6 or (key == "RANDOM" and len(shown) < 14): shown.append((a.strip()[:420], b.strip()[:420]))
for key in sorted(same | differ):
    print(f"{key}: same {same[key]} (both raise {raised[key]}), differ {differ[key]}")
for a, b in shown: print("  main  ", a, "\n  change", b)
