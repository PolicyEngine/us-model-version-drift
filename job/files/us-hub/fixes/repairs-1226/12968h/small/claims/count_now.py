"""Main, 6ade61da and the new commit against the law, by this round's own calculation (calc.py), with rules.py and own.py as cross-checks. Dollars.
python3 -I -B count_now.py"""
import sys, pathlib, json, collections, copy
H = pathlib.Path(__file__).parent; sys.path.insert(0, str(H)); import calc, rules, own
def load(f): return [(r[0], {int(q): dict(x) for q, x in r[1].items()}, r[2]) for r in json.load(open(H / f))]
def room(e, y): return -(-min(-e[y]["day"], 371) // 7)
def tally(title, claims, kinds=None):
    T = collections.defaultdict(collections.Counter); worst = collections.defaultdict(float); X = {}; D = collections.Counter()
    for i, (y, e, l) in enumerate(claims):
        m, b, n = (v / 2 for v in (calc.january(e, y), calc.benefit(e, y, False), calc.benefit(e, y, True)))
        D["main"] += abs(m - float(rules.model(e, y, "main"))) > .005; D["now"] += abs(n - float(rules.model(e, y, "final"))) > .005; D["before"] += abs(b - float(own.new_f(e, y))) > .005
        ok = lambda v: abs(v - l) < .005
        for t in ["all"] + ([kinds[i]] if kinds else []):
            for v, a in (("6ade61da", b), ("now", n)):
                C = T[t, v]; C["claims"] += 1; C["both" if ok(m) and ok(a) else "only now" if ok(a) else "only main" if ok(m) else "neither"] += 1; d = abs(a - l) - abs(m - l)
                C["further"] += d > .005; C["moved"] += abs(b - n) > .005
                if d > worst[t, v] + .005: worst[t, v] = d; X[t, v] = (y, e, "main", m, v, a, "law", l)
    print(f"== {title}: calculations that differ {dict(D)}")
    for k in sorted(T): c = T[k]; print("  ", *k, "|", c["claims"], "| both", c["both"], "| only now", c["only now"], "| only main", c["only main"], "| neither", c["neither"], "| further", c["further"], f"by up to {worst[k]:,.2f}", "| moved", c["moved"])
    for k in sorted(X):
        if k[1] == "now" and k[0] != "all": print("   worst", k, X[k])
def draws(mode, n=60000):
    """The check's draw: seed 31, last year's start day blank. mode: other (older claims with other wages), same (the same three wages), long (the same, 4 to 24 weeks out of work)"""
    src = (H / "draw.py").read_text().split("claims = [draw()")[0]; argv = sys.argv; sys.argv = ["x", "1"]; g = {"__name__": "d", "__file__": str(H / "draw.py")}; exec(compile(src, "draw", "exec"), g); sys.argv = argv
    R = g["R"]; R.seed(31); out, kinds, law = [], [], collections.Counter(); D = calc.date
    for _ in range(n):
        c = g["draw"](); y = c["year"]; e = c["entries"]; x = e[y]
        if y - 1 not in e or x["day"] >= 0 or x["paid_entered"] is not None: continue
        w, _, need = rules.terms(x["h"], x["s"], x["b"], D.fromisoformat(c["start"]))
        if c["paid_before"] and w and c["served"] is None and x["weeks"] and x["covered"] >= need and rules.a_week(w, x["earned"]) is not None: continue
        e[y - 1]["day"] = 0; older = c["last"] == "claim before it"
        if older:
            k = R.uniform(.85, 1.1)
            if mode == "other": e[y - 1].update({q: int(x[q] * k) for q in "hsb"})
            if mode == "long": e[y - 1]["weeks"] = min(R.choice([4, 8, 12, 16, 20, 24]), max((D.fromisoformat(c["start"]) - D(y - 1, 1, 1)).days // 7, 0))
            if R.random() < .6: e[y - 1].update(was_paid=True, covered=10 ** 7)
        same = calc.last_year_of_claim(e, y, False) is not None
        kinds.append("same claim" + ("" if same else ", kept main's") if not older else "older claim, " + ("kept main's" if not same else "more weeks than fit" if e[y - 1]["weeks"] > room(e, y) else "fits one claim"))
        out.append((y, {q: dict(z) for q, z in e.items()}, c["law"]))
    return out, kinds
if __name__ == "__main__":
    A, B = load("r6451.json"), load("r13452.json"); tally("6,451", A); tally("13,452", B); tally("19,903", A + B)
    five = [(y, {y: x}, h) for y, x, h in json.load(open(H / "group5000.json"))]; print("5,000 unchanged:", all(calc.benefit({k: v for k, v in e.items()}, y, True) == calc.benefit(e, y, False) for y, e, _ in five))
    for mode in ("other", "same", "long"):
        c, k = draws(mode); tally(f"draw, {mode}", c, k); json.dump(c, open(H / f"drawn.{mode}.json", "w"))
