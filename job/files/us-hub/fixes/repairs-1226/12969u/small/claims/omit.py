"""Claims from the year before with last year entered for the same claim, and one part of last year left out: the claim history, or the weeks out of work.
python3 -I -B omit.py <number of draws> <seed>"""
import sys, pathlib, collections; sys.path.insert(0, str(pathlib.Path(__file__).parent)); import draw as DR
from draw import *
KEYS = ("h", "t", "q", "lh", "lt", "lq", "prior", "received", "insured")
def omit_draws(n, seed, what):
    R = random.Random(seed); kept = []
    for _ in range(n):
        d = DR.draw(R, only_earlier=True)
        if not possible(d): continue
        c, y = d["c"], d["y"]
        if what == "history" and not c["prior"]: continue
        entry = lambda yy: dict({k: c[k] for k in KEYS}, weeks=c["out"][yy][0], earned=c["out"][yy][1], paid_entered=None, day=(c["start"] - dt.date(yy, 1, 1)).days + (1 if c["start"] >= dt.date(yy, 1, 1) else 0))
        e = {y - 1: entry(y - 1), y: entry(y)}; settled = {k: dict(v) for k, v in e.items()}
        if what == "history": e[y - 1].update(prior=False, received=False, insured=0)
        if what == "weeks": e[y - 1].update(weeks=None)
        if what == "history+wages left": e[y - 1].update(prior=False, received=False, insured=0, lh=0, lt=0, lq=0)
        paid, used, served = law(c)
        if what == "wages left": 
            if not c["prior"]: continue
            e[y - 1].update(lh=0, lt=0, lq=0)
        if what.startswith("all but"):
            if not paid[y - 1]: continue
            e[y - 1] = dict(h=0, t=0, q=0, lh=0, lt=0, lq=0, prior=False, received=False, insured=0, weeks=None, earned=0, paid_entered=None, typed=paid[y - 1] * 100, day=e[y - 1]["day"] if what == "all but the amount" else 0)
            m_ = None
        kept.append(dict(c=c, y=y, e=e, settled=settled, law=paid[y], older=False, what=what))
    return kept
def count(kept, versions=("now", "final", "settled")):
    for v in versions:
        t = collections.Counter(); worst = (0,)
        for d in kept:
            m = model(d["e"], d["y"], "main"); a = model(d["settled"], d["y"], "final") if v == "settled" else model(d["e"], d["y"], v); l = d["law"]; f = abs(a - l) - abs(m - l)
            t["claims"] += 1; t["both" if m == l == a else "only now" if a == l else "only main" if m == l else "neither"] += 1; t["further"] += f > 0; t["nearer"] += f < 0
            if f > worst[0]: worst = (f, float(m), float(a), float(l), d["c"])
        print(v, {k: t[k] for k in ("claims", "both", "only now", "only main", "neither", "further", "nearer")}, "furthest", float(worst[0]), worst[1:] if v != "settled" else "")
if __name__ == "__main__":
    for what in ("history", "history+wages left", "weeks", "wages left", "all but the amount", "all but the amount and the day"): print("## last year without its", what); count(omit_draws(int(sys.argv[1]), int(sys.argv[2]), what))
