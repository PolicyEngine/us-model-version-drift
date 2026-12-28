"""Main, 2718991ce3, the repairs without the guard ("free") and the new commit against the rule by hand, April to December 2026; every home that ends further, and the named ones."""
import collections

import every
import law

WORDS = {"old": "the earlier commit", "free": "the repairs without the guard", "new": "the new commit"}


def show(runs):
    homes, bad = every.homes(), []
    v = {n: {int(k): x for k, x in r.items()} for n, r in runs.items()}
    apr_dec = lambda r: round(6 * r["2026-04"] + 3 * r["2026-10"], 2)  # noqa: E731
    right = []
    for h in homes:
        a, o = law.lawful(h)
        right.append(round(6 * a + 3 * o, 2))
    # the arithmetic itself: main counts everybody
    off = [i for i, h in enumerate(homes) if any(abs(x - y) > 0.02 for x, y in zip((v["main plain"][i]["2026-04"], v["main plain"][i]["2026-10"]), law.amounts(h, set())))]
    print(f"{len(homes)} homes. Main's April and October amounts differ from the hand arithmetic for everybody at home in {len(off)}", off[:5])
    bad += ["arithmetic"] if off else []
    for n in ("old", "free", "new"):
        x = [i for i in range(len(homes)) if v[f"{n} plain"][i]["2025"] != v["main plain"][i]["2025"] or v[f"{n} plain"][i]["2026-03"] != v["main plain"][i]["2026-03"]]
        print(f"2025 and March 2026, {WORDS[n]} against main: {len(x)} homes move")
        bad += ["2025"] if x else []
    x = [i for i in range(len(homes)) for n in ("main", "old", "free", "new") for r in [v[f"{n} plain"][i]] if r["2026-09"] != r["2026-04"] or r["2026-12"] != r["2026-10"]]
    print("homes whose months within a table differ:", len(set(x)))

    def count(title, picks, before, after, rows=False):
        c, big, further = collections.Counter(), collections.Counter(), []
        for i in picks:
            b, a = apr_dec(v[f"{before} plain"][i]), apr_dec(v[f"{after} plain"][i])
            gain = round(abs(b - right[i]) - abs(a - right[i]), 2)
            c["right before"] += abs(b - right[i]) < 0.02
            c["right after"] += abs(a - right[i]) < 0.02
            c["right before, wrong after"] += abs(b - right[i]) < 0.02 <= abs(a - right[i])
            side = "nearer" if gain > 0.01 else "further" if gain < -0.01 else "same distance, moved" if abs(a - b) > 0.01 else None
            if side:
                c[side] += 1
                c["$ " + side] += abs(gain)
                big[side] = max(big[side], abs(gain))
                if side == "further":
                    further.append((gain, i))
        print(f"{title} ({len(picks)}): nearer {c['nearer']} (${c['$ nearer']:,.2f}, largest {big['nearer']:,.2f}), further {c['further']} (${c['$ further']:,.2f}, largest {big['further']:,.2f}), moved without a change of distance {c['same distance, moved']}; right before {c['right before']}, after {c['right after']}, right before and wrong after {c['right before, wrong after']}", flush=True)
        for gain, i in sorted(further)[: 30 if rows else 0]:
            h = homes[i]
            print("   ", i, h.get("name", ""), h["entries"], h["own"], [apr_dec(v[f"{n} plain"][i]) for n in ("main", "old", "free", "new")], "by law", right[i], "; ".join(f"{p['name']} {p['age']} {p['wage']}{' care' if p['care'] else ''}{' ids ' + '+'.join(p['ids']) if p['ids'] else ''}{' married ' + p['spouse'] if p['spouse'] else ''} [{p['tu']}{p['role'][0]}]" for p in h["people"]))
        return c

    blocks = {b: [i for i, h in enumerate(homes) if h["block"] == b] for b in ("ordinary", "with other adults", "named")}
    drawn = blocks["ordinary"] + blocks["with other adults"]
    for n in ("old", "free", "new"):
        print(f"##### {WORDS[n]} against main", flush=True)
        count("all drawn homes", drawn, "main", n, rows=n != "free")
        for b in ("ordinary", "with other adults"):
            count("  " + b, blocks[b], "main", n)
        for e in ("none", "children", "one", "partial", "all"):
            count(f"  ids: {e}", [i for i in drawn if homes[i]["entries"] == e], "main", n)
    print("##### the new commit against the earlier one", flush=True)
    c = count("all drawn homes", drawn, "old", "new")
    for e in ("none", "children", "one", "partial", "all"):
        count(f"  ids: {e}", [i for i in drawn if homes[i]["entries"] == e], "old", "new")
    back = [i for i in drawn if apr_dec(v["new plain"][i]) != apr_dec(v["free plain"][i])]
    print("##### what the guard does: homes whose amount differs with and without it")
    count("the guard", back, "free", "new")
    print("of these the earlier commit was nearer than main in", sum(abs(apr_dec(v["old plain"][i]) - right[i]) < abs(apr_dec(v["main plain"][i]) - right[i]) - 0.01 for i in back), "and further in", sum(abs(apr_dec(v["old plain"][i]) - right[i]) > abs(apr_dec(v["main plain"][i]) - right[i]) + 0.01 for i in back))
    x = [i for i in back if apr_dec(v["new plain"][i]) != apr_dec(v["main plain"][i])]
    print("of these not at main's amount:", len(x), x[:5])

    print("##### one home beside another, with the same ids in both", flush=True)
    for n in ("main", "old", "new"):
        x = [i for i in range(len(homes)) if v[f"{n} pairs"][i] != v[f"{n} plain"][i]]
        print(f"{n}: {len(x)} of {len(homes)} change", x[:5])
        bad += ["pairs"] if x and n == "new" else []
    x = [i for i in range(len(homes)) if v["new defaults"][i] != v["new plain"][i]]
    print(f"every default entered: {len(x)} of {len(homes)} change", x[:5])
    y = [i for i in v["new single"] if v["new single"][i] != v["new plain"][i]]
    print(f"each alone in a calculation: {len(y)} of {len(v['new single'])} change", y[:5])
    bad += ["defaults"] * bool(x) + ["single"] * bool(y)

    print("##### named homes, a year 2026: main / 2718991ce3 / new / by law; size in October main, old, new", flush=True)
    for i in blocks["named"]:
        h = homes[i]
        a, o = law.lawful(h)
        got = [v[f"{n} plain"][i]["2026"] for n in ("main", "old", "new")] + [round(9 * a + 3 * o, 2)]
        miss = [k for k, w in enumerate(h["want"]) if w is not None and abs(got[k] - w) > 0.02]
        bad += [f"named {i}"] if miss else []
        print("   ", h["name"], "|", " / ".join(f"{g:,.2f}" for g in got), "| size", *[v[f"{n} plain"][i]["size"] for n in ("main", "old", "new")], "| Apr, Oct", *[v[f"{n} plain"][i][m] for n in ("main", "old", "new") for m in ("2026-04", "2026-10")], f"EXPECTED {h['want']}" if miss else "", flush=True)
    return bad
