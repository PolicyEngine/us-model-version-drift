"""Main, 4418b80643 and the new commit against the county's rule by hand."""
import collections
import ga_homes as K


def word(before, now, want):
    d = abs(before - want) - abs(now - want)
    return d, "nearer" if d > 0.005 else "further" if d < -0.005 else "same distance"


def table(name, homes, a, b, show=0):
    rows, right = [], collections.Counter()
    for h in homes:
        want, x, y = K.law(h), a[h["id"]]["grant"], b[h["id"]]["grant"]
        right["before"] += abs(x - want) < 1; right["now"] += abs(y - want) < 1
        if abs(x - y) >= 0.005:
            rows.append((*word(x, y, want), h, x, y, want))
    say = lambda some: ", ".join(f"{w} {len(n)} (largest {round(max(abs(r[0]) for r in n))})" for w in ("nearer", "further", "same distance") if (n := [r for r in some if r[1] == w])) or "none"
    print(f"##### {name}: {len(homes)} homes, {len(rows)} move: {say(rows)} | right before {right['before']}, right now {right['now']}")
    print("      2025 and 2026:", sum(h["year"] > 2024 for h in homes), "homes,", say([r for r in rows if r[2]["year"] > 2024]))
    for k in sorted({r[2]["kind"] for r in rows}):
        print("     ", k, "of", sum(h["kind"] == k for h in homes), "|", say([r for r in rows if r[2]["kind"] == k]))
    for d, w, h, x, y, want in sorted((r for r in rows if r[1] == "further"), key=lambda q: q[0])[:show]:
        print("   further", round(-d, 2), h["id"], h["kind"], [(q["age"], q["unit"], q["role"], q["income"], q["property"], q["aid"]) for q in h["people"]], "before", x, "now", y, "law", want)
    return rows


def show(R):
    homes, bad = K.homes(), 0
    print("homes", len(homes), "years", K.YEARS, dict(collections.Counter(h["kind"] for h in homes)))
    wrong = [h["id"] for h in homes for i, q in enumerate(h["people"]) if bool(q["aid"]) != R["new plain"][h["id"]]["aid"][i]]
    print("people whose SSI or supplement differs from the hand rule:", len(wrong), wrong[:20])
    m, o, n = (R[f"{t} plain"] for t in ("main", "old", "new"))
    table("main to 4418b80643", homes, m, o)
    table("main to the new commit", homes, m, n, show=30)
    table("4418b80643 to the new commit", homes, o, n, show=30)
    older = [h for h in homes if all(k in K.OLD_SOURCES for q in h["people"] for k in q["income"])]
    table("main to the new commit, homes without income or with wages, Social Security, unemployment pay or veterans' benefits only", older, m, n, show=10)
    one = [h["id"] for h in homes if h["kind"] in K.ONE_CASE]; moved = [i for i in one if o[i]["grant"] != n[i]["grant"]]; bad += len(moved)
    print("one adult, one couple or registered partners:", len(one), "homes, different from 4418b80643:", len(moved), moved[:5])
    left = [h for h in homes if abs(n[h["id"]]["grant"] - K.law(h)) >= 1]
    print("still off by $1 or more at the new commit:", len(left), dict(collections.Counter(h["kind"] for h in left)))
    for h in left[:20]:
        print("   still off", h["id"], h["kind"], h["people"], "now", n[h["id"]]["grant"], "law", K.law(h), n[h["id"]]["aid"])
    for t in ("main", "old", "new"):
        diff = [k for k, v in R[f"{t} plain"].items() if abs(v["grant"] - R[f"{t} pairs"][k]["grant"]) > 0.02 or abs(v["snap"] - R[f"{t} pairs"][k]["snap"]) > 0.02]; bad += len(diff)
        print(t, "homes that another household before them changes:", len(diff), diff[:5])
    diff = [k for k, v in n.items() if v["grant"] != R["new blanks"][k]["grant"]]; bad += len(diff)
    print("homes that the default entries change:", len(diff), diff[:5])
    for a, b, some in (("main", "new", m), ("4418b80643", "new", o)):
        snap = [n[k]["snap"] - some[k]["snap"] for k in n]; print("SNAP from", a, "to the new commit moves in", sum(abs(x) > 0.5 for x in snap), "homes, from", round(min(snap)), "to", round(max(snap)))
    print("##### named homes | main, 4418b80643, new commit, law | from main, from 4418b80643")
    for h in K.named_homes():
        v = [R[f"{t} named"][h["id"]]["grant"] for t in ("main", "old", "new")]; w = K.law(h); off = abs(v[2] - w) > 0.02; bad += off
        aid = R["new named"][h["id"]]["aid"] != [bool(q["aid"]) for q in h["people"]]
        print("     ", h["id"], *v, w, "|", *(word(x, v[2], w)[1] if abs(x - v[2]) >= 0.005 else "same" for x in v[:2]), "OFF" if off else "", "AID DIFFERS" if aid else "")
    print("##### the same facts entered in different ways, 2025 | main, 4418b80643, new commit, expected, why")
    for name, _, want, why in K.entries():
        v = [R[f"{t} entries"][name] for t in ("main", "old", "new")]; off = abs(v[2] - want) > 0.02; bad += off
        print("     ", name, *v, want, why, "OFF" if off else "")
    return bad
