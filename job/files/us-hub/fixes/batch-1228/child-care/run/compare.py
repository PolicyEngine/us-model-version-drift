"""compare.py OLD.json NEW.json : how far each home is from the amount by law before and after."""
import collections, json, sys
a, b = (json.load(open(p)) for p in sys.argv[1:3])
for state in a:
    if state.startswith("examples"):
        for x, y in zip(a[state], b[state]): print(f"  EXAMPLE {state[9:]}, {x['kind']}: before {x['got']:,.2f}, after {y['got']:,.2f}, by law {x['law']:,.2f}")
        continue
    near = far = same = right0 = right1 = 0; dn = df = 0.0; kinds = collections.defaultdict(list); left = collections.defaultdict(list)
    for x, y in zip(a[state], b[state]):
        assert x["kind"] == y["kind"] and x["law"] == y["law"]
        d0, d1 = abs(x["got"] - x["law"]), abs(y["got"] - y["law"])
        right0 += d0 < .5; right1 += d1 < .5
        row = (x["got"], y["got"], x["law"])
        if d1 < d0 - .05: near += 1; dn += d0 - d1
        elif d1 > d0 + .05: far += 1; df += d1 - d0; kinds[x["kind"]].append(row)
        else: same += 1
        if d1 >= .5: left[x["kind"]].append(row)
    print(f"HOMES {state}: {len(a[state])} homes, nearer {near} (sum ${dn:,.2f}), further {far} (sum ${df:,.2f}), no nearer or further {same}; at the lawful amount {right0} before, {right1} after")
    for k, v in sorted(kinds.items(), key=lambda t: -len(t[1])):
        w = max(v, key=lambda q: abs(q[1] - q[2]) - abs(q[0] - q[2])); print(f"  FURTHER {len(v):3d} {k}: largest, before {w[0]:,.2f}, after {w[1]:,.2f}, by law {w[2]:,.2f}")
    for k, v in sorted(left.items(), key=lambda t: -len(t[1]))[:14]:
        w = max(v, key=lambda q: abs(q[1] - q[2])); print(f"  OPEN    {len(v):3d} {k}: largest, before {w[0]:,.2f}, after {w[1]:,.2f}, by law {w[2]:,.2f}")
