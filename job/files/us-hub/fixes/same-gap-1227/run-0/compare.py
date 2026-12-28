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
    laws = collections.defaultdict(set)
    for e in E:
        e["law"], e["b"], e["m"] = law(e), B[e["key"]][0], M[e["key"]][0]
        table[(e["fam"], e["inc"])] = (y(law(e, B)), y(e["law"]))
        if not e["weak"]:
            laws[e["key"]].add(round(e["law"], 2))
    print("KERNEL (family, incomes: before / main, a year):", "; ".join(f"{f}{'' if prog != 'in_ssp_rcap' else ' '}{i}: {a}/{b}" for (f, i), (a, b) in sorted(table.items())))
    drop = {id(e) for e in bad}
    E = [e for e in E if id(e) not in drop]
    count, byfam, gaps, dark = collections.Counter(), collections.defaultdict(collections.Counter), collections.defaultdict(lambda: collections.defaultdict(set)), collections.Counter()
    for e in E:
        rb, rn = abs(e["b"] - e["law"]) * 12 <= 1, abs(e["m"] - e["law"]) * 12 <= 1
        amb = any(abs(x - e["law"]) * 12 > 1 for x in laws[e["key"]])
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
    n = collections.Counter(); other = []
    for e in E:
        if M[e["key"]][1] is not None and B[e["key"]][1] is not None:
            for w, R in (("before", B), ("main", M)):
                p, f = R[e["key"]]
                n[w] += 1
                if isinstance(f, str) or abs(p - f) * 12 > 1:
                    n[w + " differs"] += 1
                    if len(other) < 6 and w == "main":
                        other.append((e["fam"], e["inc"], e["ret"], e["mar"], e["cnt"], e["ids"], e["roles"], y(p), y(f), y(e["law"])))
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
    print("RIGHT BEFORE, WRONG NOW, BUT ANOTHER FAMILY HAS THE SAME ENTRIES:", sum(dark.values()), dark.most_common(8))
