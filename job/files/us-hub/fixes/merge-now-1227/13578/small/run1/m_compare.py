"""Main, the earlier commit and the new one against the hand rule: Medicaid household income and size of every person, and Medicaid, CHIP and the premium tax credit of a home."""
import collections
import m_law as L


def show(homes, R):
    law = {str(h["id"]): L.law(h) for h in homes}; by = {str(h["id"]): h for h in homes}
    clear = {i: all(law[i]) for i in law}
    print("homes", len({h["home"] for h in homes}), "entries", len(homes), "with a person whose household the law leaves open here", sum(not c for c in clear.values()))
    bad = 0

    def off(t, i, what):
        got = R[t][i]
        if what == "income":
            return sum(abs(x - l[1]) for x, l in zip(got["medicaid_household_income"], law[i]) if l)
        if what == "size":
            return sum(abs(x - l[0]) for x, l in zip(got["medicaid_household_size"], law[i]) if l)
        want = R["main law"][i]
        return sum(abs(x - y) for n in ("medicaid", "chip", "aca_ptc") for x, y in zip(got[n], want[n])) if clear[i] else None

    for a, b in (("main plain", "old plain"), ("main plain", "new plain"), ("old plain", "new plain")):
        for what in ("income", "size", "dollars"):
            near, far, top, rows, moved = collections.Counter(), collections.Counter(), collections.defaultdict(float), [], collections.Counter()
            for i, h in by.items():
                x, y = off(a, i, what), off(b, i, what)
                if x is None:
                    continue
                key = (h["group"], h["kind"], h["way"])
                if R[a][i] != R[b][i]:
                    moved[h["group"]] += 1
                d = x - y
                if abs(d) < 1 if what != "size" else d == 0:
                    continue
                (near if d > 0 else far)[key] += 1; top[d > 0] = max(top[d > 0], abs(d)); rows.append((d, i))
            right = lambda t: sum(1 for i in by if (off(t, i, what) or 0) < 1 and off(t, i, what) is not None)
            print(f"##### {a.split()[0]} to {b.split()[0]}, {what}: nearer {sum(near.values())}, at most {top[True]:,.2f}; further {sum(far.values())}, at most {top[False]:,.2f}; ordinary homes moved {moved['ordinary']}; right {right(a)} then {right(b)}")
            table = collections.defaultdict(lambda: collections.Counter())
            for c, name in ((near, "nearer"), (far, "further")):
                for (g, k, w), n in c.items():
                    table[k][f"{w} {name}"] += n
            for k in sorted(table):
                print("     ", k, dict(sorted(table[k].items())))
            if what != "size":
                for d, i in sorted(rows)[:14 if b == "new plain" else 4]:
                    if d < 0:
                        h = by[i]; f = lambda t: ([int(x) for x in R[t][i]["medicaid_household_size"]], R[t][i]["medicaid_household_income"], R[t][i]["medicaid"], R[t][i]["chip"], R[t][i]["aca_ptc"])
                        print("   further by", round(-d, 2), h["year"], h["state"], h["kind"], "|", h["way"], "|", [(q["age"], q["wages"], q["interest"], q["role"][0] + str(q["unit"]), q["parents"]) for q in h["people"]], h["f"] and h["f"]["files"], "| before", f(a), "now", f(b), "law", law[i], [R["main law"][i][n] for n in ("medicaid", "chip", "aca_ptc")])
                for d, i in sorted(rows, reverse=True)[:2]:
                    h = by[i]; print("   nearer by", round(d, 2), h["year"], h["state"], h["kind"], "|", h["way"], "|", [(q["age"], q["wages"], q["interest"]) for q in h["people"]], "before", R[a][i]["medicaid_household_income"], "now", R[b][i]["medicaid_household_income"], "law", law[i])
    still = [i for i in by if off("new plain", i, "income") >= 1 or off("new plain", i, "size")]
    print("##### the new commit away from the hand rule, entries by kind and way:", dict(collections.Counter((by[i]["kind"], by[i]["way"]) for i in still)))
    for i in still[:400:40]:
        h = by[i]; print("   ", h["year"], h["kind"], "|", h["way"], "|", [(q["age"], q["wages"], q["interest"], q["role"][0] + str(q["unit"]), q["parents"]) for q in h["people"]], h["f"] and h["f"]["files"], "now", R["new plain"][i]["medicaid_household_size"], R["new plain"][i]["medicaid_household_income"], "main", R["main plain"][i]["medicaid_household_size"], R["main plain"][i]["medicaid_household_income"], "law", law[i])

    def same(x, y):
        return all(abs(p - q) < 0.02 for n in x for p, q in zip(x[n], y[n]))
    for t, m in (("main", "pairs"), ("old", "pairs"), ("new", "pairs"), ("new", "blanks"), ("new", "single")):
        other = R[f"{t} {m}"]; diff = [i for i in other if not same(other[i], R[f"{t} plain"][i])]
        print(f"##### {t}, {m} against plain: {len(other)} results, {len(diff)} differ")
        for i in diff[:5]:
            print("   ", by[i]["kind"], by[i]["way"], by[i]["year"], other[i], "|", R[f"{t} plain"][i])
        bad |= t == "new" and bool(diff)
    print("##### limits")
    for n, r in R["new limits"].items():
        print("   ", n, "| files", r["files"], "|", *(f"{t}: size {[int(x) for x in R[t + ' limits'][n]['medicaid_household_size']]} income {R[t + ' limits'][n]['medicaid_household_income']}" for t in ("main", "old", "new")))
    print("##### 2005 to 2015, amounts entered by hand")
    for t in ("old", "new"):
        stops, other = collections.Counter(), collections.Counter(); values = 0
        for n, row in R["main early"].items():
            for v, x in row.items():
                y = R[f"{t} early"][n][v]
                if isinstance(x, str):
                    continue
                values += 1
                if isinstance(y, str):
                    stops[n.split()[0], v, n.split(", ")[0][8:]] += 1
                elif x != y:
                    other[n.split()[0], v, n.split(", ")[0][8:], str(x), str(y)] += 1
        print(f"  {t}: {values} results on main, {sum(stops.values())} stop now, {sum(other.values())} have another value; before 2015: {sum(c for k, c in stops.items() if k[0] < '2015')} stop")
        for k, c in sorted(stops.items())[:30]:
            print("     stops", c, k)
        for k, c in sorted(other.items())[-24:]:
            print("     other value", c, k)
        bad |= t == "new" and any(k[0] < "2015" for k in stops)
    return bad
