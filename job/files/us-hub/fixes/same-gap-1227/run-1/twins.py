"""Does an entry that was right before and is wrong now also fit another true family, for which the law gives main's amount?
A twin has the same people, ages and money, but other ties. An entry 'fits' when the whole situation is the same, word for word."""
import collections, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import homes as H
OWN = {pr: h for pr, h in H.HOMES.items()}
def like(f, label, kind, law, **k):
    g = H.fam(label, kind, f["people"], law, **k)
    if "ssi" in f: g["ssi"] = f["ssi"]
    return g
def twins(pr, f):
    """Other true families with the same people and facts, with the lawful amount of each."""
    p, t = f["people"], f["label"]
    kids = [k for k in p if k in "CD"]
    if pr == 11624:
        pupil = next(k for k in p if p[k][1].get("is_in_k12_school")); other = "MX"[pupil == "M"]
        # The pupil is the brother or sister of the child's only parent here.
        yield like(f, "the pupil is the parent's brother or sister", "sisters", 0, own={other: 1}, parents={"C": tuple([None, "X"] if other == "X" else ["M", None]), "M": (None, None), "X": (None, None)}, dep=[pupil])
    if pr == 11609 and "C" in p:
        x, m = p["X"][1].get("employment_income", 0), p["M"][1].get("employment_income", 0)
        law = lambda i: 8500 if i <= 13660 else 0
        yield like(f, "M is X's sister or niece, X is the only parent", "sisters", law(x), own={"X": 1}, parents={"C": (None, "X"), "M": (None, None), "X": (None, None)}, dep=["M"])
        yield like(f, "M and the child are both X's children", "siblings", law(x), own={"X": 2}, parents={"C": (None, "X"), "M": (None, "X")}, dep=["M"])
    if pr == 13192:
        w = lambda k: p[k][1].get("employment_income", 0) / 12
        net = lambda v: max(v - 90, 0)
        law = H.ms(1 + len(kids), w("M"), net(w("M")))
        for word, kind in (("X is her partner, not the father", "partners"), ("X is her brother", "sisters")):
            yield like(f, word, kind, law, own={"M": len(kids)}, parents={**{k: ("M", None) for k in kids}}, dep=[])
    if pr == 13248 and "D" not in p:
        x = p["X"][1].get("employment_income", 0) / 12
        yield like(f, "X is the child's father, not married", "partners", 12 * (629 - max(x - 160, 0)) if x == 459 else -1, own={"M": 1, "X": 1}, parents={"C": ("M", "X")}, dep=["M"])
def key(pr, f, e):
    s = H.situation(pr, [(f, e)])
    # Numbers of people who live elsewhere mean nothing; only whether two are the same does.
    for q in s["people"].values():
        for n in ("parent_1_id", "parent_2_id"):
            if q.get(n, {}).get(H.Y, 0) >= 100_000_000: q[n] = {H.Y: "elsewhere"}
        a, b = (q.pop(n, {H.Y: "-"})[H.Y] for n in ("parent_1_id", "parent_2_id"))
        q["parents"] = sorted(map(str, (a, b)))
    return json.dumps(s, sort_keys=True)
def entries_of(pr, g):
    H.HOMES[pr] = lambda: [g]
    try: return list(H.entries(pr))
    finally: H.HOMES[pr] = OWN[pr]
if __name__ == "__main__":
    import lost
    total = collections.Counter()
    for pr, is_lost in lost.RULES.items():
        for f in OWN[pr]():
            mine = [(a, e) for a, e in entries_of(pr, f) if is_lost(a, e)]
            if not mine: continue
            fits = collections.defaultdict(set)
            for g in twins(pr, f):
                for a, e in entries_of(pr, g):
                    # A parent in the home with more income goes first (26 USC 152(c)(4)(C)), so a brother or sister without income can't claim the child.
                    if pr == 11624 and any("C" in x and not any(g["own"].get(k) for k in x) for x in e["_groups"]):
                        continue
                    fits[key(pr, a, e)].add((g["label"], round(g["law"], 2), e["returns"]))
            alone = [e for a, e in mine if key(pr, a, e) not in fits]
            why = collections.Counter(x[:2] for a, e in mine for x in {y[:2] for y in fits.get(key(pr, a, e), ())})
            total[pr, "all"] += 2 * len(mine); total[pr, "told apart"] += 2 * len(alone)
            print(f"{pr} | lost {2 * len(mine)} | told apart {2 * len(alone)} | law {f['law']:.0f} | {f['label']} | the others fit {dict(why)}")
            for x in sorted({(e['returns'], e['units'], e['counts'], e['ids'], e['roles']) for e in alone}): print("      told apart:", "; ".join(x))
    print(dict(total))
