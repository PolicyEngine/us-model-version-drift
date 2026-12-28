"""Main, the earlier commit and the new one against the hand rule. Counts are entries: one home, year and way of entering it."""
import collections
import s_law as L

HOMEWIDE = ("household_net_income", "household_net_income_including_health_benefits")


def show(homes, R):
    key = lambda h: (h["home"], h["year"], h["state"])
    ids = {key(h): str(h["id"]) for h in homes if h["way"] == "ids"}
    law, open_, checked = {}, 0, collections.Counter()
    for h in homes:
        if h["way"] != "ids":
            continue
        r = R["main plain"][str(h["id"])]
        units = sorted({q["unit"] for q in h["people"]})
        rows = L.law(h, dict(zip(units, map(bool, r["medicaid_expects_to_file"]))))
        good = []
        for i, (group, covered) in enumerate(rows):
            money = r["medicaid"][i] + r["chip"][i]
            ok = covered is not None and covered == (money > 0)
            checked["left open by the hand rule" if covered is None else "same as the hand rule" if ok else "other than the hand rule"] += 1
            good.append(ok)
        ptc = [all(g for g, q in zip(good, h["people"]) if q["unit"] == u) for u in units]
        law[key(h)] = ([g for g, _ in rows], good, r, ptc)
    print("entries", len(homes), "homes and years", len(ids), "| coverage of each person with all parents named against the hand rule:", dict(checked))
    moved_ids = [t for t in ("old", "new") for h in homes if h["way"] == "ids" and R[f"{t} plain"][str(h["id"])] != R["main plain"][str(h["id"])]]
    print("entries with all parents named that move:", len(moved_ids))

    def off(t, h, what):
        got, (group, good, want, ptc) = R[t][str(h["id"])], law[key(h)]
        if what == "parent group":
            return sum(abs(x - g) for x, g in zip(got["is_parent_for_medicaid_nfc"], group) if g is not None)
        if what == "Medicaid and CHIP":
            return sum(abs(got["medicaid"][i] + got["chip"][i] - want["medicaid"][i] - want["chip"][i]) for i, g in enumerate(good) if g)
        return sum(abs(x - y) for x, y, g in zip(got["aca_ptc"], want["aca_ptc"], ptc) if g)

    for a, b in (("main plain", "old plain"), ("main plain", "new plain"), ("old plain", "new plain")):
        for what in ("parent group", "Medicaid and CHIP", "premium tax credit"):
            for group in ("ordinary", "drawn"):
                table, top, rows = collections.defaultdict(collections.Counter), collections.defaultdict(float), []
                total = collections.Counter()
                for h in homes:
                    if h["group"] != group:
                        continue
                    x, y = off(a, h, what), off(b, h, what); d = x - y
                    total["entries"] += 1; total["right before"] += x < 0.5; total["right now"] += y < 0.5
                    if abs(d) < 0.5:
                        continue
                    word = "nearer" if d > 0 else "further"
                    total[word] += 1; total[word + " sum"] += abs(d); top[word] = max(top[word], abs(d)); total["right before, wrong now"] += x < 0.5 <= y
                    table[h["kind"], h["way"]][f"{word} {h['state']} {h['year']}"] += 1; rows.append((d, h, x, y))
                print(f"##### {a.split()[0]} to {b.split()[0]} | {group} | {what}:", {k: round(v, 2) for k, v in total.items()}, "largest", {k: round(v, 2) for k, v in top.items()})
                for k in sorted(table):
                    print("     ", " | ".join(k), dict(sorted(table[k].items())))
                if b == "new plain" and what != "premium tax credit":
                    seen = collections.Counter()
                    for d, h, x, y in sorted(rows, key=lambda q: q[0]):
                        if d < 0 and seen[h["kind"], h["way"], h["state"]] < 1 and sum(seen.values()) < 16:
                            seen[h["kind"], h["way"], h["state"]] += 1
                            print("   further by", round(-d, 2), h["year"], h["state"], h["kind"], "|", h["way"], "|", [(q["age"], q["wages"], q["role"][0] + str(q["unit"]), "" if q["legal"] else "no status", q["parents"]) for q in h["people"]], "| from the law before", round(x, 2), "now", round(y, 2))
    print("##### every other amount that moves, main to the new commit")
    table = collections.defaultdict(list)
    for h in homes:
        m, n = R["main plain"][str(h["id"])], R["new plain"][str(h["id"])]
        for what, x, y in (("premium tax credit", sum(m["aca_ptc"]), sum(n["aca_ptc"])), *((w, m[w], n[w]) for w in HOMEWIDE)):
            if abs(x - y) >= 0.5:
                table[h["state"], h["year"], what].append((y - x, h))
    for k in sorted(table):
        v = [d for d, _ in table[k]]
        print("     ", *k, "|", len(v), "entries, from", round(min(v), 2), "to", round(max(v), 2))
    for k in sorted(table):
        if k[2] == "premium tax credit":
            for d, h in sorted(table[k], key=lambda q: q[0])[:3]:
                m, n = R["main plain"][str(h["id"])], R["new plain"][str(h["id"])]
                print("   ", *k, h["kind"], "|", h["way"], [(q["age"], q["wages"], "" if q["legal"] else "no status") for q in h["people"]], "before", m["aca_ptc"], m["medicaid"], m[HOMEWIDE[0]], m[HOMEWIDE[1]], "now", n["aca_ptc"], n["medicaid"], n[HOMEWIDE[0]], n[HOMEWIDE[1]])

    def same(x, y):
        return all(abs(p - q) < 0.02 for n in x for p, q in (zip(x[n], y[n]) if isinstance(x[n], list) else [(x[n], y[n])]))
    bad = 0
    for t, m in (("main", "pairs"), ("old", "pairs"), ("new", "pairs"), ("new", "blanks"), ("new", "single")):
        other = R[f"{t} {m}"]; diff = [i for i in other if not same(other[i], R[f"{t} plain"][i])]
        print(f"##### {t}, {m} against plain: {len(other)} results, {len(diff)} differ")
        by = {str(h["id"]): h for h in homes}
        for i in diff[:4]:
            print("   ", by[i]["kind"], by[i]["way"], by[i]["year"], other[i], "|", R[f"{t} plain"][i])
        bad |= t == "new" and bool(diff)
    print("##### single homes and limits: parent group and Medicaid of each person")
    for n in R["new limits"]:
        print("   ", n)
        for t in ("main", "old", "new"):
            r = R[f"{t} limits"][n]
            print("       ", t, [int(x) for x in r["is_parent_for_medicaid_nfc"]], r["medicaid"], "premium tax credit", r["aca_ptc"], "net income", r[HOMEWIDE[0]], "with health", r[HOMEWIDE[1]])
    print("##### 2005 to 2015")
    for t in ("old", "new"):
        stops, other = collections.Counter(), collections.Counter(); values = 0
        for n, row in R["main early"].items():
            for v, x in row.items():
                y = R[f"{t} early"][n][v]
                if isinstance(x, str):
                    stops["on main"] += 1
                    continue
                values += 1
                if isinstance(y, str):
                    stops[n[:4], v, n[5:]] += 1
                elif x != y:
                    other[n[:7], v, n[8:]] += 1
        gone = sum(c for k, c in stops.items() if k != "on main")
        print(f"  {t}: {values} results on main, {stops['on main']} stop there; {gone} stop here where main answers, {sum(other.values())} have another value")
        for k in sorted(other):
            print("     other value", k)
        bad |= t == "new" and gone > 0
    return bad
