"""Kansas claims from the year before, last year entered with its start day left blank. In last year's entries stands the same claim, or the claim before it (52 weeks earlier or a little more).
python3 -I -B blank_day.py <number of draws> <seed> [same]   same: every older claim keeps the three wages of the new one. Writes blank<_same>.json for the probe."""
import sys, pathlib, collections, json, random
H = pathlib.Path(__file__).parent; sys.path.insert(0, str(H)); import draw as DR
from draw import *
KEYS = ("h", "t", "q", "lh", "lt", "lq", "prior", "received", "insured")


def blank_draws(n, seed, same=False):
    R = random.Random(seed); kept = []
    for _ in range(n):
        d = DR.draw(R, only_earlier=True)
        if not possible(d): continue
        c, y = d["c"], d["y"]; jan = dt.date(y, 1, 1); last_jan = dt.date(y - 1, 1, 1); older = c["prior"] and R.random() < .5
        if older:
            old_start = c["start"] - dt.timedelta(364 + 7 * R.choice([0, 0, 0, 0, 1, 2, 5, 10])); k = R.uniform(.85, 1.1); first = R.random() < .4; paid_before = not first and R.random() < .7
            if same: o = dict(h=c["h"], t=c["t"], q=c["q"])
            else:
                o = dict(h=int(c["h"] * k), q=c["q"] if R.random() < .85 else R.choice([2, 3, 4])); rest = o["q"] - 1; o["t"] = min(max(int(c["t"] * k), o["h"] + rest), o["h"] * o["q"]) if rest else o["h"]
            o.update(start=old_start, lh=0, lt=0, lq=0, prior=not first, received=paid_before, insured=0)
            if not first: o["insured"] = int(800 * weekly(o["h"], old_start) * R.uniform(1, 2)) + 1
            if not terms(o, old_start)["ok"]: continue    # no benefit year, so not an earlier one
            room0 = max((last_jan - old_start).days // 7, 0); w = terms(o, old_start)["w"]
            room1 = ((c["start"] - max(old_start, last_jan)).days) // 7
            earned = 0 if R.random() < .75 else int(w * R.uniform(.05, 1.1)) * 100
            o["out"] = {y - 2: (min(R.choice([0, 0, 0, 1, 3, 8]), room0), 0), y - 1: (min(R.choice([0, 1, 1, 2, 3, 5, 8, 12, 17, 23]), room1), earned)}
            paid_old = law(o)[0]; c["received"] = sum(paid_old.values()) > 0
            if same and o["received"] and c["received"] and R.random() < .5: c["insured"] = o["insured"]
            if c["received"] and not c["insured"] and R.random() < .7: c["insured"] = 800 * weekly(c["h"], c["start"])
            entries = dict({k_: o[k_] for k_ in KEYS}, weeks=o["out"][y - 1][0], earned=earned)
            paid_last = paid_old[y - 1]
        else:
            entries = dict({k_: c[k_] for k_ in KEYS}, weeks=c["out"][y - 1][0], earned=c["out"][y - 1][1]); o = None
        entries.update(paid_entered=None, day=0)
        this = dict({k_: c[k_] for k_ in KEYS}, weeks=c["out"][y][0], earned=c["out"][y][1], paid_entered=None, day=(c["start"] - jan).days)
        e = {y - 1: entries, y: this}; paid, used, served = law(c)
        if d["e"][y]["paid_entered"] is not None: pass   # these claims enter no amount paid
        settled = {y - 1: dict(entries, day=((o or c)["start"] - last_jan).days + (1 if (o or c)["start"] >= last_jan else 0)), y: this}
        kept.append(dict(source="same wages" if same else "blank day", c=c, y=y, e=e, settled=settled, older=bool(o), law=paid[y]))
    return kept


def kind_of(d):
    last, this = d["e"][d["y"] - 1], d["e"][d["y"]]
    if not d["older"]: return "same claim"
    wages = all(last[k] == this[k] for k in "htq")
    return "older claim, " + ("other wages" if not wages else "same wages, other history" if any(last[k] != this[k] for k in ("prior", "received", "insured")) else "same wages and history")


def tally(kept, versions=("held", "literal", "now", "final", "settled")):
    T = collections.defaultdict(collections.Counter); W = {}
    for d in kept:
        y, l = d["y"], d["law"]; m = model(d["e"], y, "main")
        for v in versions:
            a = model(d["settled"], y, "final") if v == "settled" else model(d["e"], y, v); f = abs(a - l) - abs(m - l)
            for g in ("all", kind_of(d)):
                t = T[v, g]; t["claims"] += 1; t["both" if m == l == a else "only now" if a == l else "only main" if m == l else "neither"] += 1; t["further"] += f > 0; t["nearer"] += f < 0
                if f > W.get((v, g), (0,))[0]: W[v, g] = (f, d, m, a, l)
    return T, W


if __name__ == "__main__":
    N, seed, same = int(sys.argv[1]), int(sys.argv[2]), "same" in sys.argv; kept = blank_draws(N, seed, same); T, W = tally(kept)
    for (v, g), t in sorted(T.items()): print(v, "|", g, "|", {k: t[k] for k in ("claims", "both", "only now", "only main", "neither", "further", "nearer")}, "| furthest", float(W[v, g][0]) if (v, g) in W else 0)
    for v in ("literal", "now", "final"):    # what a user can't tell from the entries: same claim or an older one with the same wages and history
        t = sum((T[v, g] for g in ("same claim", "older claim, same wages and history")), collections.Counter()); print(v, "entries fit one claim:", dict(t))
    if ("final", "all") in W: f, d, m, a, l = W["final", "all"]; print("worst now:", float(f), "main", float(m), "now", float(a), "law", float(l), d["c"], d["e"])
