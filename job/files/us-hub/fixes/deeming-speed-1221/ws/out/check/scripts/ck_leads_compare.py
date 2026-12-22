"""Compare the two checkouts' pointed results, and a branch with a fresh simulation on each."""
import collections, json, os
import numpy as np
OUT = "/w/us-hub/fixes/deeming-speed-1221/ws/out/check"
base, new = (json.load(open(f"{OUT}/ck-leads-{label}{os.environ.get('CK_GROUP', '')}.json"))["results"] for label in ("base", "new"))
print("results", len(base), len(new), "in one only", sorted(base.keys() ^ new.keys())[:20])
groups = collections.Counter()
for name in sorted(base.keys() & new.keys()):
    if base[name] != new[name]:
        groups[name.split(" | ")[0]] += 1
        print("DIFFERENT", name, "\n     main:", str(base[name])[:260], "\n     new: ", str(new[name])[:260])
print("differences by group", dict(groups))


def near(a, b):
    try:
        return np.allclose(np.array(a, float), np.array(b, float), atol=0.01)
    except ValueError:
        return a == b


# Where a changed simulation does not match one given the change at the start.
for label, results in (("main", base), ("new", new)):
    stale = collections.defaultdict(list)
    for name, value in results.items():
        head, _, item = name.partition(" | ")
        kind, _, rest = head.partition("/")
        if kind in ("branch", "nested", "main"):
            change, _, before = rest.partition("/")
            if not near(value, results.get(f"fresh/{change} | {item}")):
                stale[kind].append(f"{change}/{before}: {item}")
    print("NOT AS FRESH on", label, {kind: len(items) for kind, items in stale.items()})
    for kind, items in stale.items():
        print("   ", kind, collections.Counter(item.split(":")[0] for item in items), items[:12])
