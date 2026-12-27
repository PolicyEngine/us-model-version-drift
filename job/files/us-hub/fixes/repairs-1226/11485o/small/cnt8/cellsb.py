"""Own look at the kinds that keep this change's result: cells inside each kind where main's result would protect many."""
import sys; sys.dont_write_bytecode = True
import collections, itertools, random, json
import make
from families import by_hand
from mirror import model, WHY, RULES
from kinds import plausible
from list54 import short
def gen(seed, N):
    R = make.R = random.Random(seed); make.pick, make.maybe = R.choice, lambda x: R.random() < x
    n = 0
    while n < N:
        F = R.choices([make.home, make.couple, make.three, make.carer, make.partner, make.birthday], [30, 15, 35, 5, 5, 10])[0]()
        P = F["people"]
        if make.maybe(.5): F["entry"] = R.choice(["ids", "ids", "ids1"])
        kids = [k for k in P if P[k]["age"] < 20 and P[k]["parents"]]
        if make.maybe(.3) and kids:
            who = R.choice(list(P)); P[who]["support"], P[who]["support_for"] = R.choice(make.MONEY), [R.choice(kids)]
            if P[who]["age"] < 20 and who not in P[P[who]["support_for"][0]]["parents"]: P[who]["support_for"] = [who]
        if make.maybe(.2):
            who = R.choice(list(P)); P[who]["wages"] = R.choice(make.WAGE)
        if F["kind"] == "three" and make.maybe(.2):
            P["own"] = make.p(R.randint(0, 17), parents=["grandmother"]); next(r for r in F["returns"] if "grandmother" in r).append("own")
        if F["kind"] == "three" and make.maybe(.2):
            P["aunt"] = make.p(R.randint(18, 24), parents=["grandmother"]); next(r for r in F["returns"] if "grandmother" in r).append("aunt")
        mu, dep = make.maybe(.5), make.maybe(.5)
        if not plausible(F): continue
        n += 1
        if F["kind"].startswith("home") and make.maybe(.15):
            P["mate"] = make.p(R.choice([19, 22, 28, 35, 45]), benefits=R.choice(make.MONEY) if make.maybe(.4) else 0); F["returns"].append(["mate"])
        yield F, dep, mu
def feats(F, dep, mu):
    P = F["people"]; f = {}
    f["entry"] = F["entry"].split(":")[0]; f["fam"] = F["kind"].split(":")[0]
    f["support on"] = "+".join(sorted((k.rstrip("0123456789"), "ssi")[0] + ("*" if p["ssi"] else "") + ("" if p["age"] >= 20 or k in ("grandmother", "parent") else "(<20)") for k, p in P.items() if p["support"])) or "-"
    f["benefits on"] = "+".join(sorted(k.rstrip("0123456789") + ("*" if p["ssi"] else "") for k, p in P.items() if p["benefits"])) or "-"
    f["ssi on"] = "+".join(sorted(k.rstrip("0123456789") for k, p in P.items() if p["ssi"])) or "-"
    f["wages on"] = "+".join(sorted(k.rstrip("0123456789") + ("st" if p["student"] else "") for k, p in P.items() if p["wages"])) or "-"
    f["n"] = len(P); f["returns"] = len(F["returns"]); f["dep"] = dep; f["mu"] = mu and any(p["spouse"] for p in P.values())
    return f
if __name__ == "__main__":
    D = collections.defaultdict(list); none = []
    for seed in map(int, sys.argv[1].split(",")):
        for F, dep, mu in gen(seed, int(sys.argv[2])):
            hand = by_hand(F); a, w = model(F, "main", dep, mu), model(F, "twins", dep, mu); why = set(WHY["last"])
            if why & RULES: continue
            d = lambda x: min(abs(x - y) for y in hand)
            r = "R" if d(w) == 0 and d(a) else "L" if d(w) > d(a) else None
            if not r: continue
            tags = {x for x in why if not x.startswith("own,") and x != "teen+relative"}
            if len(tags) > 1: tags -= {"teen parent"}
            key = next(iter(tags)) if len(tags) == 1 else "none" if not tags else "several"
            D[key].append((r, feats(F, dep, mu), (a, w, hand, short(F), F["returns"], F["entry"], dep, mu)))
    for key, rows in sorted(D.items()):
        c = collections.Counter(r for r, *_ in rows); print("==", key, dict(c), "ratio", round(c["R"] / max(c["L"], 1), 1))
        if key in ("none",):
            for r in [r for r in rows if r[0] == "L"][:40]: print("   ", r[2])
        names = list(rows[0][1])
        out = []
        for k in (1, 2):
            for combo in itertools.combinations(names, k):
                cell = collections.defaultdict(collections.Counter)
                for r, f, _ in rows: cell[tuple(f[x] for x in combo)][r] += 1
                for v, q in cell.items():
                    if q["L"] >= 10 and q["R"] < 5 * q["L"]: out.append((q["R"] / q["L"], q["R"], q["L"], dict(zip(combo, v))))
        for o in sorted(out, key=lambda o: (-o[2], o[0]))[:14]: print("   cell", o[1], ":", o[2], o[3])
