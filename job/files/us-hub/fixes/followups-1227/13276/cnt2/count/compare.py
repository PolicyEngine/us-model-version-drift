"""main against the change and against the law, which law.py works out apart from the model. Prints counts and at most 200 losers."""
import collections, json, sys

import homes, law

main, new = (json.load(open(p)) for p in sys.argv[1:3])
old = {}
num = lambda v: [float.fromhex(a) for a in v]
same = lambda a, b: abs(a - b) < 0.006
losers, bad = [], 0


def released(name, y, rows, O, N):
    """The last released version, 2.276.19, which has no entry for the earlier year, against now."""
    L = [{m: law.award(h, y, m) for m in law.readings(h, y)} for h in rows]
    for mode in ("cents", "dollars"):
        c, most = collections.Counter(), 0
        for h, a, b, l in zip(rows, O, N, L):
            if mode in l:
                v = l[mode]
                c["both" if same(a, v) and same(b, v) else "now" if same(b, v) else "release" if same(a, v) else "neither"] += 1
                d = abs(b - v) - abs(a - v)
                c["closer"] += d < -0.006
                if d > 0.006:
                    c["further"] += 1
                    c["further, single without children"] += h["student"] == "head" and not h["deps"] and not h["married"]
                    c["further, right under the other reading"] += any(same(b, w) for w in l.values())
                    most = max(most, d)
        print("    release against now,", mode, dict(c), "by at most", most)
    print("    right in the release under every reading and wrong now under one:", sum(all(same(a, v) for v in l.values()) and not all(same(b, v) for v in l.values()) for a, b, l in zip(O, N, L)))


def line(name, y, rows, M, N, whole, note=""):
    global bad
    L = [{m: law.award(h, y, m) for m in law.readings(h, y)} for h in rows]
    text = []
    for mode in ("cents", "dollars"):
        c, most, far = collections.Counter(), 0, collections.Counter()
        for h, a, b, l, w in zip(rows, M, N, L, whole):
            if mode not in l:
                continue
            v = l[mode]
            k = "both" if same(a, v) and same(b, v) else "now" if same(b, v) else "main" if same(a, v) else "neither"
            c[k] += 1
            if k == "neither" and h["student"] == "head" and not h["deps"] and not h["married"]:
                c["neither, single without children"] += 1
            if abs(b - v) > abs(a - v) + 0.006:
                c["further"] += 1
                most = max(most, abs(b - v) - abs(a - v))
                losers.append((name, mode, {k: v for k, v in h.items() if v and k not in ("state", "student", "kind")}, h["kind"], "law", l, "main", a, "now", b, "whole", w))
            step = abs(a - v) - abs(b - v)
            c["nearer"] += step > 0.006
            far["nearer by"], far["further by"] = far["nearer by"] + max(0, step), far["further by"] + max(0, -step)
            far["main"], far["now"] = max(far["main"], abs(a - v)), max(far["now"], abs(b - v))
        text.append(f"{mode}: {sum(c[k] for k in ('both', 'now', 'main', 'neither'))} | both {c['both']} now {c['now']} main {c['main']} neither {c['neither']} (single {c['neither, single without children']}) | further {c['further']} by at most {most} | most off main {far['main']} now {far['now']} | nearer {c['nearer']} by {far['nearer by']:.0f} in all, further {c['further']} by {far['further by']:.0f} in all")
    fault = sum(all(same(a, v) for v in l.values()) and not all(same(b, v) for v in l.values()) for a, b, l in zip(M, N, L))
    strict = sum(same(a, c) and same(a, d) and not (same(b, c) and same(b, d)) for a, b, c, d in ((a, b, law.award(h, y, "cents"), law.award(h, y, "dollars")) for a, b, h in zip(M, N, rows)))
    either = sum(any(same(b, v) for v in l.values()) for b, l in zip(N, L)), sum(any(same(a, v) for v in l.values()) for a, l in zip(M, L))
    bad += fault
    up, down = [b - a for a, b in zip(M, N) if b - a > 0.006], [a - b for a, b in zip(M, N) if a - b > 0.006]
    print(f"{name}{note} ({len(rows)}): two different lawful grants {sum(len(set(l.values())) == 2 for l in L)}, main's result kept {sum(not w for w in whole)}, kept and different from main {sum(not w and not same(a, b) for a, b, w in zip(M, N, whole))}")
    for t in text:
        print("   ", t)
    print(f"    right on main under every reading and wrong now under one: {fault}; right on main by both returns, whatever is entered, and wrong now: {strict} | right under a reading: now {either[0]}, main {either[1]} | up {len(up)} at most {max(up, default=0)}, down {len(down)} at most {max(down, default=0)}")


G = homes.groups()
for name, (y, option, rows) in G.items():
    m, n = main[name], new[name]
    if not option and not name.startswith("named"):
        print(name, len(rows), "without the earlier year, different in any bit:", {k: sum(a != b for a, b in zip(m[k], n[k])) for k in ("award", "sai", "tax")}, "| flag true", sum(n["whole"]))
        continue
    M, N, W = num(m["award"]), num(n["award"]), n["whole"]
    free = [i for i, h in enumerate(rows) if not h.get("entry") and not h.get("amt")]
    ret = [law.tax_return(rows[i], y - 2, "cents") for i in free]
    off = max((abs(num([m["agi"][i]])[0] - float(t["agi"])) for i, t in zip(free, ret)), default=0), max((abs(num([m["taxable"][i]])[0] - float(t["taxable"])) for i, t in zip(free, ret)), default=0)
    if max(off) > 0.02:
        print("  NOTE", name, "the model's adjusted gross income and taxable income differ from the hand return by at most", off)
    if name.startswith("named") or name == "broadband":
        print("#####", name)
        for i, h in enumerate(rows):
            print("  ", h["kind"], "| main", M[i], "now", N[i], *(("release", num(old[name]["award"])[i]) if name in old else ()), "law", {k: law.award(h, y, k) for k in law.readings(h, y)}, "| index", round(num(m["sai"])[i], 2), round(num(n["sai"])[i], 2), "| tax", round(num(m["tax"])[i], 2), round(num(n["tax"])[i], 2), "| whole", W[i], *(("| broadband aid", num(m["acp"])[i], num(n["acp"])[i], "net income", num(n["net"])[i] - num(m["net"])[i]) if "acp" in m else ()))
        continue
    line(name, y, rows, M, N, W)
    if name.startswith(("students", "mixed", "deferral", "care")):
        parts = {"entered": lambda h: h.get("entry"), "deductions with cents, nothing entered": lambda h: (h["ed"] or h["sl"] or h["pen"]) and not h.get("entry"), "no deductions, nothing entered": lambda h: not (h["ed"] or h["sl"] or h["pen"] or h.get("entry"))} if name.startswith("students") else {k: (lambda h, k=k: h["kind"] == k) for k in dict.fromkeys(h["kind"] for h in rows)} if name.startswith(("deferral", "care")) else {"no self-employment": lambda h: not h["se"], "self-employed": lambda h: h["se"]}
        parts |= {kind: lambda h, k=kind: h["kind"] == k for kind in dict.fromkeys(h["kind"] for h in rows)} if name.startswith("students") else {}
        for part, test in parts.items():
            pick = [i for i, h in enumerate(rows) if test(h)]
            before = len(losers)
            line("  " + name, y, [rows[i] for i in pick], [M[i] for i in pick], [N[i] for i in pick], [W[i] for i in pick], ", " + part)
            del losers[before:]
    if name.startswith(("minimum", "305")):
        T = [[float(law.tax_return(h, y - 2, k)["line24"]) for k in law.readings(h, y)][-1] for h in rows]
        tm, tn = num(m["tax"]), num(n["tax"])
        print("    tax within 50 cents of the law: main", sum(abs(a - b) < 0.501 for a, b in zip(tm, T)), "now", sum(abs(a - b) < 0.501 for a, b in zip(tn, T)), "| to the cent: main", sum(same(a, b) for a, b in zip(tm, T)), "now", sum(same(a, b) for a, b in zip(tn, T)), "| further now", sum(abs(b - t) > abs(a - t) + 0.006 for a, b, t in zip(tm, tn, T)), "| tax above zero by law and zero on main", sum(t > 0 and a == 0 for a, t in zip(tm, T)))
for y in ():
    a, b = main[f"filers {y}"], new[f"filers {y}"]
    print("filers", y, len(a["amt"]), "with a minimum tax", sum(v > 0 for v in num(b["amt"])), "| different in any bit: minimum tax", sum(p != q for p, q in zip(a["amt"], b["amt"])), "income tax", sum(p != q for p, q in zip(a["tax"], b["tax"])))
print("RIGHT ON MAIN UNDER EVERY READING, WRONG NOW, over all groups (the parts count twice):", bad)
print("LOSERS", len(losers), collections.Counter((l[0], l[1]) for l in losers))
show = [l for l in losers if l[0].startswith(("students", "mixed", "deferral"))] + [l for l in losers if not l[0].startswith(("students", "mixed", "deferral"))]
for l in show[:190]:
    print("LOSER", *l)
print("DONE")
