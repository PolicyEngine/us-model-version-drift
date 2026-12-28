"""Main, ce6e8cfb8e ("old") and the new commit against the amounts by hand, a year; every home that ends further; one home beside another; every default entered; alone."""
import collections

import md_homes as K


def show(runs):
    homes, bad = K.all_homes(), []
    expected = K.named()[1]
    v = {n: {int(k): x for k, x in r.items()} for n, r in runs.items()}
    for n, r in v.items():
        s = [i for i, x in r.items() if isinstance(x, str)]
        if s:
            print("STOPS", n, len(s), r[s[0]])
            bad.append(f"stops in {n}")
    if bad:
        return bad
    law = [K.amount(h) for h in homes]
    rule = [K.amount(h, law=False) for h in homes]
    M, O, N = (v[f"{n} plain"] for n in ("main", "old", "new"))
    print(len(homes), "homes;", dict(collections.Counter(h["kind"] for h in homes)), "| unclear", sum(bool(h["unclear"]) for h in homes))
    off = [i for i in range(len(homes)) if abs(N[i] - rule[i]) > 0.06]
    print(f"the new commit differs from its own rule by hand (the law, with the cents of a pension kept) in {len(off)} homes")
    for i in off[:25]:
        print("   ", i, homes[i], "model", N[i], "hand", rule[i], "law", law[i])
    bad += ["rule"] if off else []
    still = [i for i in range(len(homes)) if abs(N[i] - law[i]) > 0.06]
    print(f"the new commit isn't at the lawful amount in {len(still)} homes; the cents of monthly income alone explain {sum(abs(rule[i] - N[i]) < 0.06 for i in still)}")
    for i in still[:40]:
        print("   ", i, homes[i]["kind"], homes[i]["year"], "main", M[i], "old", O[i], "new", N[i], "law", law[i], brief(homes[i]))

    def count(title, picks, before, after, rows=0):
        c, big, further = collections.Counter(), collections.Counter(), []
        for i in picks:
            gain = round(abs(before[i] - law[i]) - abs(after[i] - law[i]), 2)
            c["right before"] += abs(before[i] - law[i]) < 0.06
            c["right after"] += abs(after[i] - law[i]) < 0.06
            s = "nearer" if gain > 0.06 else "further" if gain < -0.06 else None
            if s:
                c[s] += 1
                c["$ " + s] += abs(gain)
                big[s] = max(big[s], abs(gain))
                if s == "further":
                    further.append((gain, i))
        print(f"{title} ({len(picks)}): nearer {c['nearer']} (${c['$ nearer']:,.2f}, largest {big['nearer']:,.2f}), further {c['further']} (${c['$ further']:,.2f}, largest {big['further']:,.2f}); right before {c['right before']}, after {c['right after']}", flush=True)
        for gain, i in sorted(further)[:rows]:
            print("   ", i, homes[i]["kind"], homes[i]["year"], "main", M[i], "old", O[i], "new", N[i], "law", law[i], brief(homes[i]), flush=True)

    clear = [i for i, h in enumerate(homes) if not h["unclear"]]
    kinds = list(dict.fromkeys(h["kind"] for h in homes))
    for title, before, after, rows in (("ce6e8cfb8e against main", M, O, 60), ("the new commit against main", M, N, 200), ("the new commit against ce6e8cfb8e", O, N, 200)):
        print("#####", title, flush=True)
        for kind in kinds:
            count(kind, [i for i in clear if homes[i]["kind"] == kind], before, after, rows if kind != "named" else 0)
        for year in (2025, 2026):
            count(f"random, {year}", [i for i in clear if homes[i]["kind"] == "random" and homes[i]["year"] == year], before, after)
    print("##### unclear homes: main / ce6e8cfb8e / new / one lawful reading", flush=True)
    for i, h in enumerate(homes):
        if h["unclear"]:
            print("   ", h["kind"], h["year"], M[i], O[i], N[i], law[i], h["unclear"], brief(h))
    print("##### one home beside another; every default entered; alone", flush=True)
    for n in ("main", "old", "new"):
        x = [i for i in range(len(homes)) if abs(v[f"{n} pairs"][i] - v[f"{n} plain"][i]) > 0.06]
        print(f"{n}: {len(x)} of {len(homes)} change beside another home", [(i, v[f"{n} plain"][i], v[f"{n} pairs"][i]) for i in x[:6]])
        bad += [f"pairs {n}"] if x and n == "new" else []
    x = [i for i in range(len(homes)) if abs(v["new defaults"][i] - N[i]) > 0.06]
    y = [i for i in v["new single"] if abs(v["new single"][i] - N[i]) > 0.06]
    print(f"every default entered: {len(x)} change", x[:5], f"| alone, only its own entries: {len(y)} of {len(v['new single'])} change", [(i, brief(homes[i]), N[i], v["new single"][i]) for i in y[:8]])
    bad += ["defaults"] * bool(x) + ["single"] * bool(y)
    print("##### named homes: main / ce6e8cfb8e / new / by law", flush=True)
    for i, h in enumerate(homes):
        if h["kind"] == "named":
            wrong = [f"{n} was expected at {e}" for n, e, got in zip(("main", "ce6e8cfb8e"), expected[h["label"]], (M[i], O[i])) if e is not None and abs(got - e) > 0.06]
            print("   ", h["label"], "|", " / ".join(f"{x:,.0f}" if x == round(x) else f"{x:,.2f}" for x in (M[i], O[i], N[i], law[i])), "| unclear" if h["unclear"] else "", "| " + "; ".join(wrong) if wrong else "", flush=True)
            bad += [f"expected {h['label']}"] if wrong else []
    return bad


def brief(h):
    usual = K.person(0)
    who = "; ".join(f"{k} {p['age']}" + "".join(f" {name}" if value is True else f" {name} {value if name == 'hours' else f'{value / 100:.2f}'}" for name, value in p.items() if name != "age" and value != usual.get(name)) for k, p in h["people"].items())
    return f"[{who}; {'on assistance' if h['enrolled'] else 'applies'}{'; care %.2f' % (h['care'] / 100) if h['care'] else ''}]"
