"""Main, the earlier commit and the new one against the county's rule by hand."""
import collections
import ga_homes as K


def table(name, homes, a, b):
    seen, rows = collections.defaultdict(collections.Counter), []
    for h in homes:
        want, x, y = K.law(h), a[h["id"]]["grant"], b[h["id"]]["grant"]
        c = seen[h["year"]]; c["homes"] += 1; c["right before"] += abs(x - want) < 1; c["right now"] += abs(y - want) < 1
        if abs(x - y) < 0.005:
            continue
        d = abs(x - want) - abs(y - want); word = "nearer" if d > 0.005 else "further" if d < -0.005 else "same distance"
        c["moved"] += 1; c[word] += 1; c["largest " + word] = max(c["largest " + word], round(abs(d))); rows.append((d, word, h, x, y, want))
    print(f"##### {name}")
    for y in sorted(seen):
        print("     ", y, dict(seen[y]))
    kinds = collections.Counter((r[1], r[2]["kind"]) for r in rows)
    for k, n in sorted(kinds.items()):
        print("     ", *k, n, "largest", round(max(abs(r[0]) for r in rows if (r[1], r[2]["kind"]) == k)))
    return rows


def show(R):
    homes, bad = K.homes(), 0
    print("homes", len(homes), "years", K.YEARS)
    wrong = [h["id"] for h in homes for i, q in enumerate(h["people"]) if bool(q["aid"]) != R["new plain"][h["id"]]["aid"][i]]
    print("people whose SSI or supplement differs from the hand rule:", len(wrong), wrong[:20])
    rows = table("main to the earlier commit", homes, R["main plain"], R["old plain"])
    rows = table("main to the new commit", homes, R["main plain"], R["new plain"])
    seen = collections.Counter()
    for d, word, h, x, y, want in sorted(rows, key=lambda q: q[0]):
        if word == "further" and seen[h["kind"], h["year"]] < 3:
            seen[h["kind"], h["year"]] += 1; print("   further", round(-d, 2), h["id"], h["kind"], [(q["age"], q["unit"], q["role"], q["income"]) for q in h["people"]], "main", x, "now", y, "law", want)
    left, n = collections.Counter(), 0
    for h in homes:
        y, want = R["new plain"][h["id"]]["grant"], K.law(h)
        if abs(y - want) >= 1:
            left[h["kind"]] += 1
            if h["kind"] in ("one adult", "retiree under 65", "married couple", "parent with children", "couple with one spouse of 65 or older", "one adult of 65 or older") and n < 20:
                n += 1; print("   still off", h["id"], h["kind"], h["people"], "now", y, "law", want, R["new plain"][h["id"]]["aid"])
    print("still off by $1 or more at the new commit, by kind:", dict(left))
    for m in ("plain", "limits", "years"):
        n = [k for k in R[f"new {m}"] if R[f"new {m}"][k] != R[f"old {m}"][k]]; bad += len(n)
        print(m, "homes where the earlier and the new commit differ in any amount:", len(n), n[:5])
    for t in ("main", "old", "new"):
        n = [k for k, v in R[f"{t} plain"].items() if abs(v["grant"] - R[f"{t} pairs"][k]["grant"]) > 0.02 or abs(v["snap"] - R[f"{t} pairs"][k]["snap"]) > 0.02]; bad += len(n)
        print(t, "homes that another household before them changes:", len(n), n[:5])
    n = [k for k, v in R["new plain"].items() if v["grant"] != R["new blanks"][k]["grant"]]; bad += len(n)
    print("homes that the default entries change:", len(n), n[:5])
    snap = [R["new plain"][k]["snap"] - R["main plain"][k]["snap"] for k in R["new plain"]]
    print("SNAP moves in", sum(abs(x) > 0.5 for x in snap), "homes, from", round(min(snap)), "to", round(max(snap)))
    for m, some in (("limits", K.limit_homes()), ("years", K.year_homes())):
        print("#####", m, "| main, earlier commit, new commit, law")
        for h in some:
            v = [R[f"{t} {m}"][h["id"]]["grant"] for t in ("main", "old", "new")]
            off = abs(v[2] - K.law(h)) > 0.02; print("     ", h["id"], *v, K.law(h), "OFF" if off else "")
    return bad
