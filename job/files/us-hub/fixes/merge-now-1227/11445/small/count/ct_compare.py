"""Main, 1b13f687ec ("old") and the new commit against the amounts by hand, a year; every home that ends further; other wordings for the rest of a family total; one home beside another."""
import collections

import ct_homes as K
import ct_law as L
import ct_rule as W


def show(runs):
    homes, bad = K.all_homes(), []
    v = {n: {int(k): x for k, x in r.items()} for n, r in runs.items()}
    stops = {n: [i for i, x in r.items() if isinstance(x, str)] for n, r in v.items()}
    for n, s in stops.items():
        if s:
            print("STOPS", n, len(s), v[n][s[0]])
            bad.append(f"stops in {n}")
    if bad:
        return bad
    law = [h["law"] for h in homes]
    hand = {w: [W.year_total(h, w) for h in homes] for w in W.WORDINGS}
    print(len(homes), "homes;", collections.Counter(h["kind"] if h["note"] else "named" for h in homes))
    for n, w in (("main", "main"), ("new", "pooled"), ("opt", "by_hours")):
        off = [i for i in range(len(homes)) if abs(v[f"{n} plain"][i] - hand[w][i]) > 0.06]
        print(f"the {n} commit's amounts differ from its own rule by hand in {len(off)} homes")
        for i in off[:12]:
            print("   ", i, homes[i]["kind"], homes[i]["note"], v[f"{n} plain"][i], hand[w][i], homes[i]["people"], homes[i]["spm"])
        bad += [f"rule {n}"] if off else []

    def side(before, after, i):
        gain = round(abs(before - law[i]) - abs(after - law[i]), 2)
        return gain, "nearer" if gain > 0.06 else "further" if gain < -0.06 else "same distance, moved" if abs(after - before) > 0.06 else None

    def count(title, picks, before, after, rows=0):
        c, big, further = collections.Counter(), collections.Counter(), []
        for i in picks:
            gain, s = side(before[i], after[i], i)
            c["right before"] += abs(before[i] - law[i]) < 0.06
            c["right after"] += abs(after[i] - law[i]) < 0.06
            if s:
                c[s] += 1
                c["$ " + s] += abs(gain)
                big[s] = max(big[s], abs(gain))
                if s == "further":
                    further.append((gain, i))
        print(f"{title} ({len(picks)}): nearer {c['nearer']} (${c['$ nearer']:,.2f}, largest {big['nearer']:,.2f}), further {c['further']} (${c['$ further']:,.2f}, largest {big['further']:,.2f}), moved at the same distance {c['same distance, moved']}; right before {c['right before']}, after {c['right after']}", flush=True)
        for gain, i in sorted(further)[:rows]:
            h = homes[i]
            kids = "; ".join(f"{k['age']}: {k['hours']} h{'' if k['hours_entered'] else ' (left out)'}, {k['cost']} a month, entered {k['entry']}{' disabled' if k['disabled'] else ''}{' ' + str(k['second']) if k['second'] else ''}" for k in h["kids"])
            print("   ", i, h["year"], h["note"], "| pay", h["pay"], "| total", h["total"], "|", kids, "| main", v["main plain"][i], "old", v["old plain"][i], "new", v["new plain"][i], "by hours", v["opt plain"][i], "law", law[i], flush=True)
        return c

    M, O, N, H = (v[f"{n} plain"] for n in ("main", "old", "new", "opt"))
    drawn = [i for i, h in enumerate(homes) if h["note"]]
    group = lambda kind: [i for i in drawn if homes[i]["kind"] == kind]  # noqa: E731
    kinds = sorted({homes[i]["kind"] for i in drawn})
    for name, col in (("1b13f687ec", O), ("the new commit", N), ("the optional commit (by hours)", H)):
        print(f"##### {name} against main", flush=True)
        for kind in kinds:
            count(kind, group(kind), M, col)
            count("  the entries tell", [i for i in group(kind) if homes[i]["tells"]], M, col, 60)
            count("  the entries tell, hours of the eligible children too", [i for i in group(kind) if homes[i]["tells"] and homes[i].get("hours") != "no hours"], M, col)
            count("  the entries can't tell", [i for i in group(kind) if not homes[i]["tells"]], M, col)
        for note in sorted({homes[i]["note"] for i in group("random")}):
            count(f"  random, {note}", [i for i in group("random") if homes[i]["note"] == note], M, col)
        for how in sorted({homes[i]["note"].split("; ")[1] for i in group("second parent")}):
            count(f"  second parent, {how}", [i for i in group("second parent") if homes[i]["note"].endswith("; " + how)], M, col)
        older = [i for i in group("random") if any(not L.able(k) and k["hours"] for k in homes[i]["kids"])]
        count("  random, an older child in paid care", older, M, col)
    print("##### the new commit against 1b13f687ec", flush=True)
    for kind in kinds:
        count(kind, group(kind), O, N, 25)
    print("##### the optional commit (by hours) against the new commit", flush=True)
    for kind in kinds:
        count(kind, group(kind), N, H, 12)
    whole = [i for i in group("random") if homes[i]["note"] == "total" and any(not L.able(k) and k["hours"] and k["hours_entered"] for k in homes[i]["kids"])]
    for name, col in (("1b13f687ec", O), ("the new commit", N), ("by hours", H)):
        count(f"random, only a total, an older child with hours entered: {name} against main", whole, M, col, 20 if col is N else 0)

    print("##### other wordings for the rest of a family total, by hand, against the new commit's", flush=True)
    for w in ("equal", "all_equal", "by_hours"):
        for kind in kinds:
            count(f"{w}, {kind}", group(kind), hand["pooled"], hand[w])
        partly = [i for i in group("random") if homes[i]["note"] in ("some and total", "0 for unknown")]
        count(f"{w}, random homes with a charge for some children and a total", partly, hand["pooled"], hand[w])
        count(f"{w} against main, random", group("random"), hand["main"], hand[w])

    print("##### one home beside another with entries for the year; every default entered; alone", flush=True)
    for n in ("main", "old", "new", "opt"):
        x = [i for i in range(len(homes)) if abs(v[f"{n} pairs"][i] - v[f"{n} plain"][i]) > 0.06]
        print(f"{n}: {len(x)} of {len(homes)} change beside another home", [(i, homes[i]["note"] or homes[i]["kind"], v[f"{n} plain"][i], v[f"{n} pairs"][i]) for i in x[:6]])
        bad += [f"pairs {n}"] if x and n in ("new", "opt") else []
    x = [i for i in range(len(homes)) if abs(v["new defaults"][i] - N[i]) > 0.06]
    y = [i for i in v["new single"] if abs(v["new single"][i] - N[i]) > 0.06]
    print(f"every default entered: {len(x)} change", x[:5], f"| alone: {len(y)} of {len(v['new single'])} change", y[:5])
    bad += ["defaults"] * bool(x) + ["single"] * bool(y)
    x = [i for i in range(len(homes)) if side(O[i], v["old pairs"][i], i)[1] == "further"]
    print(f"1b13f687ec beside another home: {len(x)} end further from the law than alone, at most", max([round(abs(v['old pairs'][i] - law[i]) - abs(O[i] - law[i]), 2) for i in x], default=0))

    print("##### named homes: main / 1b13f687ec / new / by hours / by law", flush=True)
    for i, h in enumerate(homes):
        if not h["note"]:
            print("   ", h["kind"], "|", " / ".join(f"{x:,.2f}" for x in (M[i], O[i], N[i], H[i], law[i])), "| beside another home:", " / ".join(f"{v[n + ' pairs'][i]:,.2f}" for n in ("main", "old", "new")), "" if h["tells"] else "| the entries can't tell", "" if side(M[i], N[i], i)[1] != "further" else "| FURTHER than main", flush=True)
    return bad
