"""compare.py OUT LABEL: before and main against the lawful amount, and what each trial repair does. Amounts are the month x 12."""
import collections, json, os, sys
import homes as H
OUT, LABEL = sys.argv[1:3]
load = lambda w: json.load(open(f"{OUT}/{w}-{LABEL}.json")) if os.path.exists(f"{OUT}/{w}-{LABEL}.json") else None
B, M, F0, F1 = (load(w) for w in ("before", "main", "fix0", "fix1"))
C = collections.Counter
y = lambda x: round(x * 12)
E = H.entries(LABEL)
print(f"\n===== {LABEL}: {len(E)} homes in", dict(C(e["set"] for e in E)))


def law(e, R):
    k = H.law_of(e)
    if k is None:
        return None
    if isinstance(k, (int, float)):
        return float(k)
    x = [R[H.canon(one)] for one in (k if isinstance(k, list) else [k])]
    return None if any(isinstance(v, str) for v in x) else sum(x)


kern, bad, use, open_law = {}, [], [], []
for e in E:
    e["law"], e["b"], e["m"] = law(e, M), B[e["key"]], M[e["key"]]
    e["f"] = [None if R is None else R[e["key"]] for R in (F0, F1)]
    if any(isinstance(x, str) for x in (e["b"], e["m"], *e["f"])):
        bad.append(e)
    elif e["law"] is None:
        open_law.append(e)
    else:
        use.append(e)
        kern[e["set"] if e["set"] == "resident parents" else "", e["fam"], e["inc"]] = y(e["law"])
    # A marital unit is 'an unmarried person, or a married and co-habiting couple' (entities.py).
    e["true"] = not (e["fam"] in H.MARRIED and e["mar"] == "apart")
print("failed", len(bad), [next(x for x in (e["b"], e["m"], *e["f"]) if isinstance(x, str)) for e in bad[:2]])
print("LAW a year:", "; ".join(f"{s and s + ' '}{f} i{i} {v}" for (s, f, i), v in sorted(kern.items())))
laws = collections.defaultdict(set)
for e in use:
    if e["true"]:
        laws[e["key"]].add(round(e["law"], 2))
ok = lambda x, e: abs(x - e["law"]) * 12 <= 1
for e in use:
    e["kind"] = ("right both", "GAP", "right only now", "wrong both")[(0 if ok(e["m"], e) else 1) if ok(e["b"], e) else (2 if ok(e["m"], e) else 3)]
    e["say"] = "untrue entry" if not e["true"] else "fits another family" if any(abs(x - e["law"]) * 12 > 1 for x in laws[e["key"]]) else "settled"
for s in dict.fromkeys(e["set"] for e in use):
    print(f"COUNT {s}:", {" | ".join(k): n for k, n in sorted(C((e["kind"], e["say"]) for e in use if e["set"] == s).items())})
print("COUNT all:", {" | ".join(k): n for k, n in sorted(C((e["kind"], e["say"]) for e in use).items())})
gap = [e for e in use if e["kind"] == "GAP" and e["say"] == "settled"]
if gap:
    print("largest too much and too little a year:", max(y(e["m"]) - y(e["law"]) for e in gap), min(y(e["m"]) - y(e["law"]) for e in gap))
for s in dict.fromkeys(e["set"] for e in gap):
    g = [e for e in gap if e["set"] == s]
    print(f"GAP ROWS {s}: {len(g)} settled, by family", dict(C(e["fam"] for e in g)))
    by = collections.defaultdict(list)
    for e in g:
        by[e["fam"], e["ret"], e["ids"], e["cnt"], e["spm"]].append(e)
    lines = collections.defaultdict(list)
    for (fam, ret, ids, cnt, spm), x in by.items():
        amounts = "; ".join(f"i{i} {b}>{m} law {l}" for i, b, m, l in sorted({(e["inc"], y(e["b"]), y(e["m"]), y(e["law"])) for e in x}))
        lines[fam, ret, ids, spm, amounts].append(f"{cnt} x{len(x)} ({'/'.join(sorted({e['mar'] for e in x}))}; {'/'.join(sorted({e['roles'] for e in x}))})")
    for (fam, ret, ids, spm, amounts), x in sorted(lines.items())[:34]:
        print(f"   {fam} {ret} ids={ids} spm={spm} | counts {', '.join(x)} | {amounts}")
    if len(lines) > 34:
        print("   and", len(lines) - 34, "more")
for number, name in ((0, "fix0"), (1, "fix1")):
    if (F0, F1)[number] is None:
        continue
    n, lost, still = C(), C(), C()
    for e in use:
        r, x = ok(e["f"][number], e), e["f"][number]
        if e["kind"] == "GAP":
            n["gap home " + ("right" if r else "still wrong") + " | " + e["say"]] += 1
            if not r and e["say"] == "settled":
                still[e["set"], e["fam"], e["ret"], e["cnt"], e["ids"], e["spm"], y(x), y(e["law"])] += 1
        elif ok(e["m"], e) and not r:
            n["RIGHT ON MAIN, WRONG WITH IT | " + e["say"]] += 1
            lost[e["set"], e["say"], e["fam"], "i" + e["inc"], e["ret"], e["mar"], "cnt=" + e["cnt"], "ids=" + e["ids"], e["roles"], "spm=" + e["spm"], f"before {y(e['b'])} main {y(e['m'])} with it {y(x)} law {y(e['law'])}"] += 1
        elif r and not ok(e["m"], e):
            n["wrong on main, right with it | " + e["say"]] += 1
        elif not r and abs(x - e["m"]) * 12 > 1:
            n["wrong both ways, " + ("nearer" if abs(x - e["law"]) < abs(e["m"] - e["law"]) else "further") + " | " + e["say"]] += 1
    print(name.upper(), dict(n), "| law not worked out, moved:", sum(abs(e["f"][number] - e["m"]) * 12 > 1 for e in open_law), "of", len(open_law))
    for what, times in lost.most_common(24):
        print("     LOST", times, "x", *what)
    for what, times in still.most_common(12):
        print("     STILL", times, "x", *what)
pick, seen, sigs = [], set(), C()
for e in sorted(gap, key=lambda e: (-abs(y(e["m"]) - y(e["law"])), e["set"] == "base")):
    k = (e["set"], e["fam"], e["ids"] != "none", e["cnt"] != "none")
    if k not in seen and sigs[e["set"]] < 3 and len(pick) < 9:
        seen.add(k); sigs[e["set"]] += 1
        pick.append((" ".join(map(str, [e["set"], e["fam"], "i" + e["inc"], e["ret"], e["mar"], "cnt=" + e["cnt"], "ids=" + e["ids"], e["roles"], "spm=" + e["spm"], f"month x 12: {y(e['b'])}>{y(e['m'])} law {y(e['law'])}"])), e["home"]))
json.dump(pick, open(f"{OUT}/alone-{LABEL}.json", "w"))
