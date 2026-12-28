"""Compare before and main with the lawful amount. Prints counts and at most 200 rows. Amounts a year (December x 12)."""
import collections, json, sys
import homes as H
OUT, PROGS, ROWS = sys.argv[1], sys.argv[2].split(","), int(sys.argv[3])
y = lambda x: round(x * 12) if isinstance(x, (int, float)) else x
left = ROWS
for prog in PROGS:
    try:
        B, M = (json.load(open(f"{OUT}/{w}-{prog}.json")) for w in ("before", "main"))
    except FileNotFoundError as x:
        print(prog, "NO RESULT", x); continue
    E = list(H.indiana() if prog == "in_ssp_rcap" else H.entries(prog))
    bad = [e for e in E if any(isinstance(R[e["key"]][0], str) for R in (B, M))]
    print(f"\n===== {prog}: {len(E)} homes, {len(bad)} failed", [M[e["key"]][0] if isinstance(M[e["key"]][0], str) else B[e["key"]][0] for e in bad[:2]])
    table = {}
    def law(e, R=M):
        k = e["kernel"] if "kernel" in e else H.kernel(prog, e["fam"], e["inc"])
        if not k:
            return 0.0
        return sum(R[H.canon(one)][0] for one in (k if isinstance(k, list) else [k]))
    laws, every = collections.defaultdict(set), collections.defaultdict(set)
    for e in E:
        e["law"], e["b"], e["m"] = law(e), B[e["key"]][0], M[e["key"]][0]
        table[(e["fam"], e["inc"])] = (y(law(e, B)), y(e["law"]))
        every[e["key"]].add(round(e["law"], 2))
        if not e["weak"]:
            laws[e["key"]].add(round(e["law"], 2))
    # A couple whose units are apart is compared with every family, others only with families entered in the usual way.
    others = lambda e: every[e["key"]] if e["weak"] else laws[e["key"]]
    print("KERNEL (family, incomes: before / main, a year):", "; ".join(f"{f}{'' if prog != 'in_ssp_rcap' else ' '}{i}: {a}/{b}" for (f, i), (a, b) in sorted(table.items())))
    drop = {id(e) for e in bad}
    E = [e for e in E if id(e) not in drop]
    count, byfam, gaps, dark = collections.Counter(), collections.defaultdict(collections.Counter), collections.defaultdict(lambda: collections.defaultdict(set)), collections.Counter()
    for e in E:
        rb, rn = abs(e["b"] - e["law"]) * 12 <= 1, abs(e["m"] - e["law"]) * 12 <= 1
        amb = any(abs(x - e["law"]) * 12 > 1 for x in others(e))
        kind = ("right both", "right before, wrong now", "right only now", "wrong both")[(0 if rn else 1) if rb else (2 if rn else 3)]
        count[kind, "same entries as another family" if amb else "settled"] += 1
        byfam[e["fam"]][kind[:12] + ("?" if amb else "")] += 1
        if rb and not rn:
            at = (e["fam"], e["ret"], e["mar"], e["cnt"], e["ids"], e["spm"])
            if amb:
                dark[at[:2] + (e["cnt"], e["ids"], y(e["b"]), y(e["m"]))] += 1
            else:
                gaps[at][(e["inc"], y(e["b"]), y(e["m"]), y(e["law"]))].add(e["roles"])
    print("COUNT", {" | ".join(k): n for k, n in count.most_common()})
    for f, c in byfam.items():
        print("  ", f, dict(c))
    # the website's stored defaults
    import os
    n = collections.Counter(); other = []
    for w in ("main", "patched"):
        if os.path.exists(f"{OUT}/{w}-{prog}.json"):
            R = json.load(open(f"{OUT}/{w}-{prog}.json"))
            for e in E:
                p, f = R[e["key"]]
                if f is not None and not isinstance(p, str):
                    n[w] += 1
                    if isinstance(f, str) or abs(p - f) * 12 > 1:
                        n[w + " differs"] += 1
                        if len(other) < 6:
                            other.append((w, e["fam"], e["inc"], e["ret"], e["mar"], e["cnt"], e["ids"], e["roles"], y(p), y(f), y(e["law"])))
    print("DEFAULTS STORED", dict(n), other)
    print("GAP ROWS, settled:", len(gaps), "ways of entering")
    share = max(left // (len(PROGS) - PROGS.index(prog)), 1)
    lines = []
    merged = collections.defaultdict(list)
    for at, d in gaps.items():
        text = "; ".join(f"i{i} {b}>{m} law {l} [{'/'.join(sorted(r))}]" for (i, b, m, l), r in sorted(d.items()))
        merged[at[0], at[1], at[4], at[5], text].append(f"{at[2]}+{at[3]}")
    for (fam, ret, ids, spm, text), who in sorted(merged.items()):
        lines.append(f"  {fam} {ret} ids={ids} spm={spm} marital+count: {', '.join(who)} :: {text}")
    for line in lines[:share]:
        print(line)
    left -= min(len(lines), share)
    if len(lines) > share:
        print("   and", len(lines) - share, "more")
    # wrong on both sides: nearer or further?
    d = collections.defaultdict(lambda: [0, 0, 0.0])
    for e in E:
        x, z = abs(e["b"] - e["law"]) * 12, abs(e["m"] - e["law"]) * 12
        if x > 1 and z > 1 and abs(x - z) > 1:
            d[e["fam"]][z > x] += 1
            d[e["fam"]][2] = max(d[e["fam"]][2], round(z - x))
    print("WRONG BOTH: nearer, further, largest step away:", {k: tuple(v) for k, v in d.items()})
    # the change itself, and a repair
    import os
    for w in ("after", "patched", "followup"):
        if os.path.exists(f"{OUT}/{w}-{prog}.json"):
            R = json.load(open(f"{OUT}/{w}-{prog}.json"))
            n = collections.Counter(); worse = collections.Counter()
            for e in E:
                r = R[e["key"]][0]
                if isinstance(r, str):
                    n["failed"] += 1; continue
                rb, rn, rr = (abs(v - e["law"]) * 12 <= 1 for v in (e["b"], e["m"], r))
                amb = "?" if any(abs(x - e["law"]) * 12 > 1 for x in others(e)) else ""
                if rb and not rn:
                    n[("gap home right" if rr else "gap home wrong") + amb] += 1
                    if not rr and not amb:
                        worse["still", e["fam"], e["ret"], e["cnt"], e["ids"], e["spm"], e["roles"], y(r), y(e["law"])] += 1
                elif rn and not rr:
                    n["right on main, wrong here" + amb] += 1
                    worse["new" + amb, e["fam"], e["ret"], e["mar"], e["cnt"], e["ids"], y(r), y(e["law"])] += 1
                elif rr and not rn:
                    n["wrong on main, right here" + amb] += 1
            print(w.upper(), dict(n))
            if w != "after":
                for what, times in worse.most_common(14):
                    print("     ", times, "x", *what)
    pick, seen = [], set()
    for e in E:
        k = (e["fam"], e["ret"], e["ids"] if prog != "in_ssp_rcap" else e["roles"])
        settled = abs(e["b"] - e["law"]) * 12 <= 1 < abs(e["m"] - e["law"]) * 12 and not any(abs(x - e["law"]) * 12 > 1 for x in others(e))
        if settled and k not in seen and len(pick) < 9:
            seen.add(k)
            name = " ".join([e["fam"], "i" + e["inc"], e["ret"], e["mar"], "count=" + e["cnt"], "ids=" + e["ids"], "roles=" + e["roles"], "spm=" + e["spm"], f"dec x12 {y(e['b'])}>{y(e['m'])} law {y(e['law'])}"])
            pick.append((name, e["home"]))
            k = e["kernel"] if "kernel" in e else H.kernel(prog, e["fam"], e["inc"])
            for one in (k if isinstance(k, list) else [k]):
                if one and not any(n == "LAW " + e["fam"] + " i" + e["inc"] for n, _ in pick):
                    pick.append(("LAW " + e["fam"] + " i" + e["inc"], one))
    json.dump(pick, open(f"{OUT}/alone-{prog}.json", "w"))
    print("RIGHT BEFORE, WRONG NOW, BUT ANOTHER FAMILY HAS THE SAME ENTRIES:", sum(dark.values()), dark.most_common(8))
