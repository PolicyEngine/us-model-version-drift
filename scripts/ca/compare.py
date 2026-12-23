import json, sys
a, b = (json.load(open(f)) for f in sys.argv[1:3])
print("policyengine-us", a["us"], "core", a["core"])
for k, right in a["values"].items():
    other = b["values"][k]
    d = {v: round(other[v] - right[v], 2) for v in right if abs(other[v] - right[v]) > 0.02}
    print(k, "|", right, "|", d or "same")
