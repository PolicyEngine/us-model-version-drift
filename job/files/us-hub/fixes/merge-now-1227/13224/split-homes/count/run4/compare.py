"""compare.py <main.json> <before.json> <now.json>: made-up homes at three commits against the hand rule. Dollars a year (April times twelve)."""
import collections, json, sys
from rule import lawful

M, B, N = (json.load(open(f)) for f in sys.argv[1:4])
homes = M["homes"]
assert homes == B["homes"] == N["homes"]


def text(h):
    units = {}
    for p in h["people"]:
        bits = [str(p["age"])]
        for key, word in (("ssi", "SSI"), ("hs", "school"), ("undoc", "undocumented"), ("wed", "married")):
            if p[key]: bits.append(word)
        for key, word in (("wages", "w"), ("support", "cs"), ("benefit", "dis"), ("rent", "rent"), ("bank", "savings"), ("mark", "own")):
            if p[key]: bits.append(f"{word}{p[key]}")
        if p["noid"]: bits.append("no id")
        units.setdefault(p["unit"], []).append(f"{p['role']} {' '.join(bits)}".strip())
    return " | ".join("; ".join(u) for u in units.values())


rows = []
for h in homes:
    law = sorted(12 * x for x in lawful(h))
    a, b, c = (12 * sum(X["out"][h["id"]][0]) for X in (M, B, N))
    off = lambda v: min(abs(v - x) for x in law)
    rows.append((h, a, b, c, law, off(a), off(b), off(c)))


def line(name, some, i, j):
    """Distances i -> j: 5 main, 6 before the repair, 7 now."""
    near = [r[i] - r[j] for r in some if r[j] < r[i] - 0.5]
    far = [r[j] - r[i] for r in some if r[j] > r[i] + 0.5]
    print(f"{name} | {len(some)} | {len(near)} | {max(near, default=0):,.0f} | {sum(near):,.0f} | {len(far)} | {max(far, default=0):,.0f} | {sum(far):,.0f} | {sum(r[j] < 0.5 for r in some)}")


drawn = [r for r in rows if r[0]["part"] != "named"]
print(len(drawn), "drawn homes and years,", len(rows) - len(drawn), "named ones")
print("\n## One SPM unit: now against be76e74594")
one = [r for r in drawn if r[0]["part"] == "one unit"]
diff = [r for r in one if abs(r[2] - r[3]) > 0.005]
sizes = [r for r in one if N["out"][r[0]["id"]][1] != B["out"][r[0]["id"]][1]]
print(len(one), "homes,", len(one) - len(diff), "with the same grant,", len(diff), "with another,", len(sizes), "with another size")
print(collections.Counter((r[0]["kind"], r[0]["entry"], "nearer" if r[7] < r[6] else "further" if r[7] > r[6] else "same distance") for r in diff))
for r in diff[:40]:
    print("ONE", r[0]["id"], r[0]["kind"], r[0]["entry"], "|", text(r[0]), "|", *(f"{x:,.0f}" for x in r[1:4]), "| law", r[4])
print("\n## Distances\nhomes | number | nearer | most | sum | further | most | sum | right after")
for title, i, j in (("main -> be76e74594", 5, 6), ("main -> now", 5, 7), ("be76e74594 -> now", 6, 7)):
    print("#", title)
    line("one unit", one, i, j)
    for part in ("split", "shared"):
        for entry in ("ids", "part of the ids", "counts", "no ids"):
            line(f"{part}, {entry}", [r for r in drawn if r[0]["part"] == part and r[0]["entry"] == entry], i, j)
print("\n## Several SPM units: now and main")
for part in ("split", "shared"):
    for entry in ("ids", "part of the ids", "counts", "no ids"):
        some = [r for r in drawn if r[0]["part"] == part and r[0]["entry"] == entry]
        print(part, entry, len(some), "homes:", sum(abs(r[1] - r[3]) < 0.005 for r in some), "as on main,", sum(abs(r[1] - r[2]) < 0.005 for r in some), "as on main at be76e74594")
print("\n## Homes further from the law than on main (all with complete ids first)")
far = [r for r in drawn if r[7] > r[5] + 0.5]
far.sort(key=lambda r: (r[0]["entry"] != "ids", r[0]["part"], -(r[7] - r[5])))
print(len(far), collections.Counter((r[0]["part"], r[0]["entry"], r[0]["kind"], "also at be76" if r[6] > r[5] + 0.5 else "new") for r in far))
shown = collections.Counter()
for r in far:
    key = (r[0]["part"], r[0]["entry"])
    shown[key] += 1
    if shown[key] <= (60 if r[0]["entry"] == "ids" else 14):
        print("FAR", r[0]["id"], r[0]["part"], r[0]["kind"], r[0]["way"], r[0]["entry"], "|", text(r[0]), "|", *(f"{x:,.0f}" for x in r[1:4]), "| law", r[4])
print("\n## Split homes with ids that aren't right now, though main was no nearer")
bad = [r for r in drawn if r[0]["part"] == "split" and r[0]["entry"] == "ids" and r[7] > 0.5 and r[7] <= r[5] + 0.5]
print(len(bad))
for r in bad[:45]:
    print("OFF", r[0]["id"], r[0]["kind"], r[0]["way"], "|", text(r[0]), "|", *(f"{x:,.0f}" for x in r[1:4]), "| law", r[4])
print("\n## Named kinds: main | be76e74594 | now | law")
for r in rows[len(drawn):]:
    print("NAMED", r[0]["id"], "|", *(f"{x:,.0f}" for x in r[1:4]), "| law", r[4], "| sizes", *(X["out"][r[0]["id"]][1] for X in (M, B, N)))
