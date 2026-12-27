"""Single homes, each alone: entries only, every blank plain input filled (the three data-year inputs left out), and only the named cause filled."""
import json, os, pathlib, sys
sys.path.insert(0, sys.argv[2])
import fz
from fz import V, ALL, EVERY, PAID, run, compare
flat = lambda x: x if isinstance(x, str) else x.tolist()
for e in json.load(open(pathlib.Path(sys.argv[2]) / os.environ.get("EXFILE", "ex.json"))):
    dropped = []
    home = {"people": {p: {} for p in e["home"]["people"]}}
    for plural, group in e["home"].items():
        if plural == "people":
            for p, d in group.items():
                for n, x in d.items():
                    (home["people"][p].__setitem__(n, x) if n in V else dropped.append(n))
        else:
            home[plural] = {n: x for n, x in group.items() if n in V or dropped.append(n)}
    one, year = [("h0_", home)], e["year"]
    cause = frozenset(n for n in e.get("cause", []) if n in EVERY)
    a, b = run(one, year)[0], run(one, year, ALL)[0]
    c = run(one, year, cause)[0] if cause else {}
    every = run(one, year, EVERY, ["household_net_income"])[0]["household_net_income"]
    d, dc = compare(a, b), compare(a, c) if cause else {}
    names = sorted(set(d) | set(dc), key=lambda n: (n not in PAID, n))
    print("EX " + json.dumps(dict(id=e["id"], year=year, cause=sorted(cause), not_in_this_version=sorted(set(dropped)) + [n for n in e.get("cause", []) if n not in EVERY],
        net=[flat(a["household_net_income"]), flat(b["household_net_income"]), flat(c["household_net_income"]) if cause else None],
        everything=every[:160] if isinstance(every, str) else flat(every),
        differ={n: [flat(a[n]), flat(b[n]), flat(c[n]) if cause else None] for n in names[:40]},
        see={n: [flat(a[n]), flat(b[n])] for n in e.get("see", []) if n in a}), separators=(",", ":")), flush=True)
