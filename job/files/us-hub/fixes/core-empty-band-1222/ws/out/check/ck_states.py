"""Change a scale several times, copying, pickling and reading it in between; compare with a separate reading of the rule."""
import copy, math, pickle, random, sys, warnings, collections
import numpy as np
warnings.simplefilter("ignore"); np.seterr(all="ignore")
from policyengine_core.parameters import ParameterNode, ParameterScale, ParameterScaleBracket
rnd = random.Random(7); inf = math.inf
DAYS = ["2015-01-01", "2018-01-01", "2020-04-06", "2024-01-01", "2026-01-01"]; READS = DAYS + ["2016-06-01", "2019-12-31", "2030-01-01", "2014-01-01"]
def at(history, day, early=False):
    ds = [d for d in history if d <= day]
    if ds: return history[max(ds)]
    return history[min(history)] if early and history else None
def rows(s, day):
    x = s(day); return list(zip(x.thresholds, getattr(x, "rates", getattr(x, "amounts", None))))
n = collections.Counter(); shown = []
for trial in range(12000):
    size = rnd.randint(2, 5); points = [0, 10, 20, 30, 50, 80, 90, inf, -inf]
    kind, comp = rnd.choice([(None, "rate"), ("single_amount", "amount"), ("marginal_amount", "amount")])
    files = []; path = rnd.choice(["t.yaml", "t.yaml", None])
    for _ in range(size): files.append(({d: rnd.choice(points) for d in sorted(rnd.sample(DAYS, rnd.randint(1, 3)))}, {"2015-01-01": rnd.choice([.1, .2, .3, .4, .5])}))
    root = ParameterNode("r", data={"a": {"brackets": [{"threshold": dict(t), comp: dict(v)} for t, v in files], "metadata": {"type": kind}}}, file_path=path)
    now = [dict(t) for t, _ in files]; log = []
    for _ in range(rnd.randint(0, 6)):
        act = rnd.choice(["set", "set", "set", "clone", "pickle", "deepcopy", "read", "span"])
        if act in ("set", "span"):
            b = rnd.randrange(size); t = rnd.choice(points); d = rnd.choice(DAYS)
            if act == "set":
                root.a[b].threshold.update(start=d, value=t); now[b] = {**{k: v for k, v in now[b].items() if k < d}, d: t}
            else:
                before = at(now[b], "2024-01-01"); root.a[b].threshold.update(period="year:2020:4", value=t)
                later = {k: v for k, v in now[b].items() if k > "2023-12-31"}; now[b] = {**{k: v for k, v in now[b].items() if k < "2020-01-01"}, "2020-01-01": t, **({"2024-01-01": before} if before is not None and "2024-01-01" not in later else {}), **later}
        elif act == "clone": root = root.clone()
        elif act == "pickle": root.clear_parent_cache(); root = pickle.loads(pickle.dumps(root))
        elif act == "deepcopy": root.clear_parent_cache(); root = copy.deepcopy(root)
        else:
            try: root(rnd.choice(READS)).a
            except ValueError: pass
        log.append(act)
    for day in READS:
        live = [(at(now[i], day), at(files[i][0], day, True), i, at(files[i][1], day)) for i in range(size)]
        live = [r for r in live if r[0] is not None and r[3] is not None]
        repeats = path is not None and any(a[0] == b[0] < inf and a[1] == b[1] < inf for k, a in enumerate(live) for b in live[k + 1:])
        want = "raises"
        if not repeats:
            want = [(r[0], r[3]) for r in sorted(live) if r[0] < inf]; top = [r[3] for r in live if r[0] == inf]
            if top: want.append((inf, sum(top)))
        try: got = rows(root.a, day)
        except ValueError as e: got = "raises"
        except Exception as e: got = repr(e)
        same = got == want or (isinstance(got, list) and isinstance(want, list) and np.shape(got) == np.shape(want) and np.allclose(got, want))
        n["same" if same else "DIFFER"] += 1; n["raises"] += want == "raises"; n["shared"] += isinstance(want, list) and len({t for t, _ in want}) < len(want)
        if not same and len(shown) < 5: shown.append((day, path, files, now, log, got, want))
print("changed several times, copied, pickled and read:", dict(n)); [print("  ", s) for s in shown]
# one-off cases
S, D = "2015-01-01", "2026-01-01"
def scale(rs, comp="rate", path="t.yaml", kind=None): return ParameterScale("t", {"brackets": [{"threshold": {S: t}, comp: {S: v}} for t, v in rs], "metadata": {"type": kind}}, path)
def show(name, f):
    try: print(name, "->", f())
    except Exception as e: print(name, "->", type(e).__name__, e)
s = scale([(0, .2), (50, .4), (80, .5)]); b = copy.deepcopy(s[1]); b.rate.update(start=S, value=.6); s.brackets.insert(2, b)
show("a bracket copied with copy.deepcopy, put beside the original with another rate", lambda: rows(s, D))
s = scale([(0, .2), (50, .4), (80, .5)]); b = s[1].clone(); b.rate.update(start=S, value=.6); s.brackets.insert(2, b)
show("the same with clone()", lambda: rows(s, D))
for T in (np.int64, np.float32, np.float64):
    s = scale([(5, 2.0), (4, 1.5)], "amount", kind="single_amount"); s[0].threshold.update(start=D, value=T(4)); show(f"highest first, 5 moved to {T.__name__}(4)", lambda: rows(s, D))
    s = scale([(0, 0), (4, .1), (9, .2)], "average_rate"); s[2].threshold.update(start=D, value=T(4)); s[1].threshold.update(start=D, value=T(4)); show(f"average rates sharing {T.__name__}(4)", lambda: rows(s, D))
s = scale([(0, .2), (50, .4)]); s.brackets = [s.brackets[1], s.brackets[0]]; s[0].threshold.update(start=D, value=0); show("brackets listed the other way round by a reform, 50 moved to 0", lambda: rows(s, D))
s = scale([(0, True), (5, False)], "amount", kind="single_amount"); s[1].threshold.update(start=D, value=0); show("true and false amounts", lambda: s(D).calc(np.array([-1, 0, 3])))
