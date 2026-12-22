import sys, pickle, random, warnings, math
import numpy as np
warnings.simplefilter("ignore")
import rv_common
from policyengine_core.parameters import ParameterScale, ParameterNode, ParameterScaleBracket
from policyengine_core.parameters import uprate_parameters, load_parameter_file
from policyengine_core.periods import instant
Base = rv_common.beside()
inf = math.inf
S, D = "2015-01-01", "2026-01-01"
def table(rows, comp="rate", kind=None, path="t.yaml"):
    return ParameterScale("tax", {"brackets": [{"threshold": {S: t}, comp: {S: v}} for t, v in rows], "metadata": {"type": kind}}, path)
def show(name, f):
    try: r = f()
    except Exception as e: r = f"{type(e).__name__}: {e}"
    print(f"PROBE {name}: {r}", flush=True)
def desc(s):
    return type(s).__name__, list(s.thresholds), list(getattr(s, "rates", getattr(s, "amounts", None)))
def calc(s, x, **k): return s.calc(np.array([float(x)]), **k)[0]

# old pickle
old = pickle.load(open(sys.argv[1], "rb"))
show("old pickle, no reform", lambda: desc(old(D)))
old[1].threshold.update(start=D, value=0)
show("old pickle, band closed (want 0.4 from 0)", lambda: desc(old(D)))
c = old.clone()
show("old pickle, cloned, band closed", lambda: desc(c(D)))

# -inf shared
for kind, comp, vals in (("single_amount", "amount", (3, 7)), ("marginal_rate", "rate", (.2, .4)), ("marginal_amount", "amount", (3, 7))):
    s = table([(-inf, vals[0]), (50, vals[1])], comp, kind)
    s[1].threshold.update(start=D, value=-inf)
    show(f"-inf shared {kind}: head", lambda: (desc(s(D)), calc(s(D), 100)))
    show(f"-inf shared {kind}: base", lambda: (desc(rv_common.as_base(Base, s)(D)), calc(rv_common.as_base(Base, s)(D), 100)))
s = table([(-inf, True), (18, False)], "amount", "single_amount"); s[1].threshold.update(start=D, value=-inf)
show("-inf shared, bool amounts, want False", lambda: (desc(s(D)), calc(s(D), 100)))

# numpy thresholds given by a reform
for ty in (np.int64, np.float32, np.float64, bool):
    s = table([(0, .2), (50, .4)])
    def go():
        s[1].threshold.update(start=D, value=ty(0)); return desc(s(D))
    show(f"reform threshold {ty.__name__}(0)", go)

# unsorted file
s = table([(100, .4), (0, .2)]); s[1].threshold.update(start=D, value=100)
show("unsorted file (100:.4, 0:.2), lower band moved up to 100; want .4", lambda: desc(s(D)))
s[1].threshold.update(start=D, value=99.99)
show("  limit 99.99", lambda: (desc(s(D)), calc(s(D), 200)))
s = table([(100, .4), (0, .2)]); s[0].threshold.update(start=D, value=0)
show("unsorted file, higher band moved down to 0; want .4", lambda: desc(s(D)))
# reform crosses bracket past another, then meets a third
s = table([(0, .1), (50, .2), (80, .3)]); s[0].threshold.update(start=D, value=80)
show("lowest moved up onto third (0->80): want .2 from 50, .3 from 80", lambda: desc(s(D)))
s = table([(0, .1), (50, .2), (80, .3)]); s[0].threshold.update(start=D, value=90); s[2].threshold.update(start=D, value=90)
show("0->90 and 80->90", lambda: desc(s(D)))

# changed twice, clone independent
s = table([(0, .2), (50, .4)]); s[1].threshold.update(start=D, value=0); a = desc(s(D)); k = s.clone(); s[1].threshold.update(start=D, value=60)
show("closed then reopened at 60", lambda: (a, desc(s(D)), "clone", desc(k(D)), "before date", desc(s("2025-12-31"))))

# positions change under a file pair
s = table([(0, .2), (0, .4), (80, .5)])
b = ParameterScaleBracket("tax[x]", data={"threshold": {S: -1}, "rate": {S: .1}}); b.parent = s; s.brackets.insert(0, b)
show("file pair, then a bracket inserted first (file pair now 1,2; want an error)", lambda: desc(s(D)))
s = table([(0, .2), (0, .4), (80, .5)]); del s.brackets[1]; s.brackets[1].threshold.update(start=D, value=0)
show("file pair removed by reform (bracket 1 deleted), then band closed (want .5)", lambda: desc(s(D)))

# replaced leaf / nodes from code
n = ParameterNode("", data={"t": {"brackets": [{"threshold": {S: 0}, "rate": {S: .2}}, {"threshold": {S: 0}, "rate": {S: .4}}]}})
show("ParameterNode(data=...) with a repeat, no file", lambda: desc(n.t(D)))
n = ParameterNode("", data={"t": {"brackets": [{"threshold": {S: 0}, "rate": {S: .2}}, {"threshold": {S: 0}, "rate": {S: .4}}]}}, file_path="f.yaml")
show("ParameterNode(data=..., file_path) with a repeat", lambda: desc(n.t(D)))

# rounding/uprating makes thresholds meet, and before-first-date backfill
def upr(kind, comp, vals):
    return ParameterNode("", data={"idx": {"values": {S: 100, D: 100.5}},
      "t": {"metadata": {"type": kind}, "brackets": [
        {"threshold": {"values": {S: 100}, "metadata": {"uprating": {"parameter": "idx", "rounding": {"type": "nearest", "interval": 50}}}}, comp: {S: vals[0]}},
        {"threshold": {"values": {S: 110}, "metadata": {"uprating": {"parameter": "idx", "rounding": {"type": "nearest", "interval": 50}}}}, comp: {S: vals[1]}}]}}, file_path="f.yaml")
for kind, comp, vals in (("marginal_rate", "rate", (.2, .4)), ("single_amount", "amount", (3, 7)), ("marginal_amount", "amount", (3, 7)), ("linear_average_rate", "average_rate", (.2, .4))):
    n = uprate_parameters(upr(kind, comp, vals))
    show(f"thresholds meet after uprating and rounding, no reform, {kind}: head", lambda: desc(n.t(D)))
    show(f"  base", lambda: desc(rv_common.as_base(Base, n.t)(D)))
s = ParameterScale("tax", {"brackets": [{"threshold": {"2020-01-01": 0}, "rate": {"2020-01-01": .2}}, {"threshold": {"2020-01-01": 0}, "rate": {"2020-01-01": .4}}]}, "f.yaml")
for br in s.brackets:
    for p in br.children.values(): p.update(period="year:2015:5", value=p("2020-01-01"))
show("file pair from 2020 copied back to 2015-2019, read 2016", lambda: desc(s("2016-01-01")))
show("  read 2020", lambda: desc(s("2020-01-01")))

# in a tree: cached instant
n = ParameterNode("", data={"g": {"t": {"brackets": [{"threshold": {S: 0}, "rate": {S: .2}}, {"threshold": {S: 50}, "rate": {S: .4}}]}}}, file_path="f.yaml")
a = desc(n(D).g.t); n.g.t[1].threshold.update(start=D, value=0); b_ = desc(n(D).g.t); n.g.t[1].threshold.update(start=D, value=50)
show("cached tree read, closed, reopened", lambda: (a, b_, desc(n(D).g.t)))

# explicit helper semantics of dropped scale: indices, inverse, to_average, right=True
s = table([(0, .2), (50, .4), (80, .5)]); s[1].threshold.update(start=D, value=0)
show("bracket_indices at 10 and 100 (3 brackets in the table)", lambda: (s(D).bracket_indices(np.array([10., 100.])), s(D).thresholds))

# random differential: files without repeats read the same; files with repeats raise on the same dates as before
rnd = random.Random(864); dates = ["2015-01-01", "2016-07-01", "2018-01-01", "2020-04-06", "2024-01-01"]
reads = dates + ["2014-12-31", "2015-06-01", "2017-01-01", "2019-12-31", "2020-04-05", "2030-01-01"]
kinds = [("marginal_rate", "rate"), ("single_amount", "amount"), ("marginal_amount", "amount"), ("linear_average_rate", "average_rate"), (None, "rate"), (None, "amount")]
same = raised = 0; bad = []
for i in range(20000):
    kind, comp = rnd.choice(kinds); nb = rnd.randint(1, 5)
    def hist(vals): return {d: rnd.choice(vals) for d in rnd.sample(dates, rnd.randint(1, 4))}
    pool = [0, 0.0, 10, 20, 30, 45.5, 100, inf, -inf, None] if rnd.random() < .5 else [rnd.randint(0, 10**6) for _ in range(12)] + [inf, None]
    brs = []
    for _ in range(nb):
        b = {"threshold": hist(pool), comp: hist([0, 1, .2, .4, 3, None])}
        if rnd.random() < .1: b.pop(rnd.choice(["threshold", comp]))
        if rnd.random() < .1 and comp != "amount": b["base"] = {S: rnd.choice([.5, 2])}
        if rnd.random() < .05: b[rnd.choice(["rate", "amount", "average_rate"])] = hist([0, 1, .2, None])
        brs.append(b)
    s = ParameterScale("r", {"brackets": brs, "metadata": {"type": kind}}, "r.yaml"); b = rv_common.as_base(Base, s)
    for d in reads:
        def r(x):
            try: return desc(x(d))
            except ValueError as e: return "ValueError " + str(e)
        h, o = r(s), r(b)
        if str(h).startswith("ValueError") and str(o).startswith("ValueError"): raised += 1
        elif h == o: same += 1
        else: bad.append((h, o, d, brs))
print("RANDOM file tables: same", same, "both raise", raised, "differ", len(bad), bad[:2])
