"""compare.py <main.json> <a2e7.json> <new.json> <joined.json>: dollars a year against the hand rule."""
import json, sys
from law import month

R = [json.load(open(f)) for f in sys.argv[1:5]]
homes = R[0]["homes"]
assert all(r["homes"] == homes for r in R)
W = ("alone", "alone, second", "among", "among, second")


def text(h):
    units = {}
    for p in h["people"]:
        bits = [p["role"] or "child", str(p["age"])] + ["SSI"] * p["ssi"] + [f"w{p['wages']}"] * bool(p["wages"]) + [f"cs{p['support']}"] * bool(p["support"]) + [f"rent{p['rent']}"] * bool(p["rent"])
        s = [str(v) for v in p["savings"] if v]
        units.setdefault(p["unit"], []).append(" ".join(bits + (["savings " + "+".join(s)] if s else [])))
    return " | ".join("; ".join(u) for u in units.values())


rows = [(h, y, 12 * month(h), [r["out"][f"{h['id']}|{y}"] for r in R]) for y in (2025, 2026) for h in homes]
drawn = [r for r in rows if r[0]["part"] != "named"]
off = lambda r, i, way="among": abs(r[3][i][way] - r[2])
print(len(rows), "homes and years,", len(drawn), "drawn")
print("\n## Nearer and further (number, most a year)\nhomes | number | right on main, at a2e7350a00, now | main -> a2e7350a00 | main -> now | a2e7350a00 -> now")
parts = list(dict.fromkeys(r[0]["part"] for r in rows))
for part in parts + ["all drawn"]:
    some = drawn if part == "all drawn" else [r for r in rows if r[0]["part"] == part]
    cells = []
    for i, j in ((0, 1), (0, 2), (1, 2)):
        d = [off(r, i) - off(r, j) for r in some]
        n, f = [x for x in d if x > 0.5], [-x for x in d if x < -0.5]
        cells.append(f"nearer {len(n)}, {max(n, default=0):,.0f}; further {len(f)}, {max(f, default=0):,.0f}")
    print(part, "|", len(some), "|", *(sum(off(r, i) < 0.5 for r in some) for i in (0, 1, 2)), "|", " | ".join(cells))
print("\n## Does another household change a result? (homes whose amount differs)")
for i, name in enumerate(("main", "a2e7350a00", "now", "now joined with main")):
    a = [r for r in rows if r[3][i]["among"] != r[3][i]["among, second"]]
    b = [r for r in rows if "alone" in r[3][i] and r[3][i]["alone"] != r[3][i]["alone, second"]]
    c = [r for r in rows if "alone" in r[3][i] and r[3][i]["alone"] != r[3][i]["among"]]
    print(name, "| among homes of its kind:", len(a), "of", len(rows), "| one home in a calculation:", len(b), "of", sum("alone" in r[3][i] for r in rows), "| alone and among differ:", len(c))
    for r in (a + b + c)[:12]:
        print("   MOVED", r[1], r[0]["id"], "|", text(r[0]), "|", r[3][i], "| law", r[2])
print("\n## Now joined with main and now: differ in", sum(r[3][2] != r[3][3] for r in rows), "homes")
print("\n## a2e7350a00 and now: homes that differ among homes of their kind")
d = [r for r in rows if r[3][1]["among"] != r[3][2]["among"]]
print(len(d))
for r in d[:60]:
    print("DIFF", r[1], r[0]["id"], "|", text(r[0]), "|", *(f"{x['among']:,.0f}" for x in r[3][:3]), "| law", r[2])
whole = [r for r in rows if all(abs(v * 100 - round(v * 100)) < 1e-6 for p in r[0]["people"] for v in p["savings"])]
print("savings in whole cents:", len(whole), "homes,", sum(any(r[3][1][w] != r[3][2][w] for w in r[3][1]) for r in whole), "differ from a2e7350a00 in any arrangement")
print("\n## Further from the law than on main now")
for r in [r for r in rows if off(r, 2) > off(r, 0) + 0.5][:40]:
    print("FAR", r[1], r[0]["id"], "|", text(r[0]), "|", *(f"{x['among']:,.0f}" for x in r[3][:3]), "| law", r[2])
bad = [r for r in rows if off(r, 2) > 0.5]
print("\n## Not right now though main is no nearer:", len(bad))
for r in bad[:45]:
    print("OFF", r[1], r[0]["id"], "|", text(r[0]), "|", *(f"{x['among']:,.0f}" for x in r[3][:3]), "| law", r[2])
print("\n## The limit, 2026 and 2025: main alone, main second | a2e7350a00 alone, second | now alone, second | law")
for r in sorted((r for r in rows if r[0]["part"] == "named"), key=lambda r: -r[1]):
    print("NAMED", r[1], r[0]["id"], "|", " | ".join(f"{x['alone']:,.0f} {x['alone, second']:,.0f}" for x in r[3][:3]), "| law", f"{r[2]:,}")
