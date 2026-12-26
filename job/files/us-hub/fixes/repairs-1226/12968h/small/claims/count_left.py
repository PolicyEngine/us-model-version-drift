"""This round's count: main, 2112e427 (a blank counts as zero) and the new commit against the law. python3 -I -B count_left.py -> left.json
Left out: last year's pay since the earlier paid year, for everyone (covered None)."""
import sys, pathlib, json, collections, random
H = pathlib.Path(__file__).parent; sys.path.insert(0, str(H)); import calc, calc_g
from count_now import load, draws
from make_probe import shape
def tally(title, claims, kinds=None, show=False):
    T = collections.defaultdict(collections.Counter); worst = collections.defaultdict(float); low = collections.defaultdict(float); high = collections.defaultdict(float); X = {}; diff = 0
    for i, (y, e, l) in enumerate(claims):
        m = calc.january(e, y) / 2; calc.LEFT = False; b = calc.benefit(e, y) / 2; calc.LEFT = True; n = calc.benefit(e, y) / 2
        diff += abs(n - calc_g.benefit(e, y, "pay") / 2) > .005
        ok = lambda v: abs(v - l) < .005
        for t in ["all"] + ([kinds[i]] if kinds else []):
            for v, a in (("2112e427", b), ("new", n)):
                C = T[t, v]; C["claims"] += 1; C["both" if ok(m) and ok(a) else "only now" if ok(a) else "only main" if ok(m) else "neither"] += 1; d = abs(a - l) - abs(m - l)
                C["further"] += d > .005; C["nearer"] += d < -.005; C["moved"] += abs(b - n) > .005; low[t, v] = max(low[t, v], l - a); high[t, v] = max(high[t, v], a - l)
                if d > worst[t, v] + .005: worst[t, v] = d; X[t, v] = (y, e, "main", m, v, a, "law", l)
    print(f"== {title}: differs from the other calculation {diff}")
    for k in sorted(T): c = T[k]; print("  ", *k, "|", c["claims"], "| both", c["both"], "| only now", c["only now"], "| only main", c["only main"], "| neither", c["neither"], "| further", c["further"], f"by up to {worst[k]:,.2f}", "| nearer", c["nearer"], f"| too low by up to {low[k]:,.2f}, too high by up to {high[k]:,.2f}", "| moved", c["moved"])
    for k in X:
        if k[1] == "new" and show: print("   worst", k, X[k])
def without_pay(claims): 
    out = []
    for y, e, l in claims:
        if y - 1 in e and e[y - 1]["was_paid"]: q = {k: dict(v) for k, v in e.items()}; q[y - 1]["covered"] = None; out.append((y, q, l))
    return out
if __name__ == "__main__":
    A, B = load("r6451.json"), load("r13452.json"); tally("6,451", A); tally("13,452", B)
    five = [(y, {y: x}, h) for y, x, h in json.load(open(H / "group5000.json"))]; print("5,000: paid by the new commit", sum(calc.benefit(e, y) > 0 for y, e, _ in five))
    R = lambda f: [(r[0], {int(q): dict(x) for q, x in r[1].items()}, r[2], r[4] if len(r) > 4 else "") for r in json.load(open(H / f))]
    base = shape(R("r6451.json"), R("r13452.json")); print("one claim with last year entered", len(base))
    full = without_pay(base); weeks = lambda e, y: "no week" if e[y - 1]["weeks"] == 0 else "one week" if e[y - 1]["weeks"] <= 1 else "more weeks"
    tally("pay left out, claims with one start day in both years", full, [weeks(e, y) for y, e, _ in full], True)
    random.Random(1226).shuffle(full); first = full[:1000]; tally("the first 1,000 of them in a random order", first, [weeks(e, y) for y, e, _ in first], True)
    json.dump(first, open(H / "left1000.json", "w")); json.dump(full, open(H / "left8075.json", "w"))
    for mode in ("other", "same", "long"):
        c, k = draws(mode); tally(f"draw, {mode}", c, k); json.dump(c, open(H / f"drawn.{mode}.json", "w"))
        kk = [z for z, (y, e, l) in zip(k, c) if e[y - 1]["was_paid"]]; w = without_pay(c); tally(f"draw, {mode}, pay left out", w, kk, True)
        if mode == "same": json.dump(w, open(H / "left.same.json", "w"))
        if mode == "long": json.dump(w, open(H / "left.long.json", "w"))
