"""cells.py: for each kind of home that keeps this change's result, groups of homes with the same entries: how many are nearer to the lawful amount than main and how many further. Plain copy of the formulas."""
import sys, pathlib, collections, itertools
sys.dont_write_bytecode = True; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import cellsb, mirror
from families import by_hand
from list54 import short
KINDS = {"close": "F6 two similar adults, one return", "benefit": "F1 benefit on a parent on SSI", "held": "F8 benefit on a parent, child on SSI", "own": "F2 young mother's own support", "grown own ssi": "F7 sibling on SSI collects", "grown own": "F7 sibling without SSI collects", "grown child": "support on a parent, grown child on SSI", "teen": "unmarked parent of 18 with wages", "teen parent": "minor parent"}
def entries(F, mu):
    P = F["people"]; C = mirror.WHY["ctx"]; ya = C["yage"]; names = sorted(P, key=lambda n: (-ya[n], n))
    def tok(n):
        p = P[n]; a = ya[n]; t = "k" if a < 13 else "t" if a < 18 else "s" if p["student"] and a < 20 else "A"
        t += "*" if p["ssi"] else ""; t += "m" if C["parent"][n] else ""; t += "c" if C["link"][n] else ""
        t += "w" if p["wages"] else ""; t += "b" if p["benefits"] else ""; t += "u" if p["support"] else ""
        return t
    return " ".join(tok(n) for n in names), "/".join("".join(str(names.index(n)) for n in sorted(r, key=names.index)) for r in F["returns"]), "couple" if mu and any(p["spouse"] for p in P.values()) else ""
band = lambda x: 0 if x == 0 else 1 if x <= 100 else 2 if x <= 200 else 3 if x <= 250 else 4
D = collections.defaultdict(list)
for seed in range(int(sys.argv[1]) if len(sys.argv) > 1 else 8):
    for F, dep, mu in cellsb.gen(4000 + seed, 60000):
        w = mirror.model(F, "twins", dep, mu); why = set(mirror.WHY["last"])
        if why & mirror.RULES: continue
        k = [x for x in why if x in KINDS]
        if len(k) > 1 and "teen parent" in k: k.remove("teen parent")
        if not k: continue
        sig = entries(F, mu); hand = by_hand(F); a = mirror.model(F, "main", dep, mu); d = lambda x: min(abs(x - y) for y in hand)
        P = F["people"]
        amt = tuple(band(sum(p[x] for p in P.values())) for x in ("wages", "benefits", "support"))
        r = "nearer" if d(w) < d(a) else "further" if d(w) > d(a) else "same"
        for x in k: D[x].append((r, sig, amt, len(k), d(a) == 0, round((d(w) - d(a)) * 12), (a, w, hand, short(F), F["returns"], F["entry"], dep, mu)))
for x in KINDS:
    rows = D[x]; T = collections.Counter(r[0] for r in rows); print(f"\n===== {KINDS[x]} | homes {len(rows)} {dict(T)}, further and right on main {sum(r[0] == 'further' and r[4] for r in rows)}, largest {max([r[5] for r in rows if r[0] == 'further'], default=0)}")
    for title, key in (("same people, returns and kinds of income", lambda r: r[1]), ("the same and the size of the amounts", lambda r: (r[1], r[2]))):
        C = collections.defaultdict(collections.Counter); big = collections.defaultdict(int); one = {}
        for r in rows:
            c = key(r); C[c][r[0]] += 1; C[c]["main right"] += r[0] == "further" and r[4]
            if r[0] == "further": big[c] = max(big[c], r[5]); one.setdefault(c, r[6])
        S = collections.defaultdict(collections.Counter)
        for c, v in C.items():
            g = "no home further" if not v["further"] else "5 or more" if v["nearer"] >= 5 * v["further"] else "under 5"
            S[g]["groups"] += 1; S[g]["nearer"] += v["nearer"]; S[g]["further"] += v["further"]; S[g]["same"] += v["same"]; S[g]["main right"] += v["main right"]
        print(" --", title, {g: dict(v) for g, v in S.items()})
        bad = sorted((c for c, v in C.items() if v["further"] and v["nearer"] < 5 * v["further"]), key=lambda c: -C[c]["further"])
        for c in bad[:26 if title.startswith("same") else 12]: print("   under 5:", c, dict(C[c]), "largest", big[c], "|", one[c] if title.startswith("same") else "")
        if title.startswith("same"):
            good = sorted((c for c, v in C.items() if v["further"] and v["nearer"] >= 5 * v["further"]), key=lambda c: -C[c]["further"])
            for c in good[:8]: print("   5 or more:", c, dict(C[c]), "largest", big[c])
