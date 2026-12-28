"""compare.py OLD.json NEW.json : how far each home is from the law before and after."""
import collections, json, sys
a, b = (json.load(open(p)) for p in sys.argv[1:3])


def table(title, key, law, unit):
    near = far = r0 = r1 = 0; dn = df = 0.0; kinds = collections.defaultdict(list); left = collections.defaultdict(list); up = collections.Counter()
    for x, y in zip(a[title], b[title]):
        assert x["kind"] == y["kind"] and x[law] == y[law]
        o, n, l = float(x[key]), float(y[key]), float(x[law])
        d0, d1 = abs(o - l), abs(n - l); r0 += d0 < .5; r1 += d1 < .5
        if d1 < d0 - .05: near += 1; dn += d0 - d1; up[x["kind"]] += 1
        elif d1 > d0 + .05: far += 1; df += d1 - d0; kinds[x["kind"]].append((o, n, l))
        if d1 >= .5: left[x["kind"]].append((o, n, l))
    print(f"HOMES {title} ({unit}): {len(a[title])} homes, nearer {near} (sum {dn:,.2f}), further {far} (sum {df:,.2f}); as by law {r0} before, {r1} after")
    for k, v in up.most_common(12): print(f"  NEARER  {v:4d} {k}")
    for word, box in (("FURTHER", kinds), ("OPEN", left)):
        for k, v in sorted(box.items(), key=lambda t: -len(t[1]))[:16]:
            w = max(v, key=lambda q: abs(q[1] - q[2])); print(f"  {word:7s} {len(v):4d} {k}: largest, before {w[0]:,.2f}, after {w[1]:,.2f}, by law {w[2]:,.2f}")


table("tips", "got", "law", "deduction, dollars a year")
tax = [y["tax"] - x["tax"] for x, y in zip(a["tips"], b["tips"])]
print(f"HOMES tips, federal income tax: rises in {sum(t > .05 for t in tax)} homes, falls in {sum(t < -.05 for t in tax)}, largest rise {max(tax):,.2f}")
for name in ("blank", "false"):
    print(f"HOMES tips, entry {name}: {sum(x != y for x, y in zip(a[name], b[name]))} of {len(a[name])} homes differ from before")
print(f"HOMES tips, occupation requirement entered: {sum(x != y for x, y in zip(a['entered'], b['entered']))} of {len(a['entered'])} homes differ from before, {sum(map(any, a['excluded']))} of them with an excluded employer")
for name in ("illinois", "both ways", "example"):
    table(name, "flag", "law flag", "teen parent factor")
    table(name, "got", "law", "program funding, dollars a year")
for x, y in zip(a["example"], b["example"]): print("  EXAMPLE", x["kind"], "| before", x["flag"], x["got"], "| after", y["flag"], y["got"], "| by law", x["law flag"], x["law"])
o = sum(x["own"] for x in a["both ways"]); print(f"HOMES both ways: the oldest child is the adult's own in {o} of {len(a['both ways'])}")
