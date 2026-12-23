import json, sys
a, b = (json.load(open(f))["values"] for f in sys.argv[1:3])
assert a.keys() == b.keys(); d = {}; n = 0
for k in a:
    n += len(a[k]); m = max(abs(x - y) for x, y in zip(a[k], b[k])); c = sum(abs(x - y) > 0.011 for x, y in zip(a[k], b[k]))
    if c: d[k] = (c, round(m, 2))
print("series", len(a), "values", n, "series that differ", len(d)); [print("  ", k, *v) for k, v in sorted(d.items(), key=lambda t: -t[1][1])[:60]]
