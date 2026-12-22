"""Compare every scale method on a scale with closed bands against the same scale with hair-wide bands, and without the closed ones."""
import collections, random, sys, warnings
import numpy as np
warnings.simplefilter("ignore"); np.seterr(all="ignore")
from policyengine_core.taxscales import LinearAverageRateTaxScale, MarginalAmountTaxScale, MarginalRateTaxScale, SingleAmountTaxScale, combine_tax_scales
EPS = 1e-7
rnd = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
def build(kind, rows):
    s = kind()
    for t, v in rows: s.insert_bracket(t, v)
    return s
def attempt(f):
    try: return f()
    except Exception as e: return type(e).__name__ + ": " + str(e)[:60]
count = collections.Counter(); bad = collections.defaultdict(list)
def check(name, got, want, note, atol=1e-3):
    count[name] += 1
    if isinstance(got, str) or isinstance(want, str): ok = isinstance(got, str) and isinstance(want, str) and got.split(":")[0] == want.split(":")[0]
    else: ok = np.shape(got) == np.shape(want) and np.allclose(np.asarray(got, float), np.asarray(want, float), atol=atol, rtol=1e-6, equal_nan=True)
    if not ok: bad[name].append((note, got, want))
def make(first=None, values=(0, .1, .2, .25, .4, .45, .6, -.1)):
    points = sorted(rnd.sample(range(-200, 201, 5), rnd.randint(1, 4)))
    if first == "zero": points = sorted({0, *[p for p in points if p > 0]})
    if first == "low": points = [-np.inf, *points]
    rows, hair, last, merged = [], [], [], []
    for p in points:
        size = rnd.choice([1, 1, 2, 3]); vs = [rnd.choice(values) for _ in range(size)]
        rows += [(p, v) for v in vs]; hair += [((-1e12 + n if p == -np.inf and n else p) + (n * EPS if p != -np.inf else 0), v) for n, v in enumerate(vs)]
        last.append((p, vs[-1])); merged.append((p, sum(vs)))
    return points, rows, hair, last, merged
def away(points): return np.array(sorted({float(x) for p in points if np.isfinite(p) for x in (p - 1.3, p + 1.3)} | {-321.5, 0.7, 333.3, 1234.5}))
N = int(sys.argv[2]) if len(sys.argv) > 2 else 6000
for i in range(N):
    zero = i % 2 == 0
    pts, rows, hair, last, _ = make("zero" if zero else None)
    if len(rows) == len(pts): continue
    M = MarginalRateTaxScale; c, h, l = (lambda: build(M, rows)), (lambda: build(M, hair)), (lambda: build(M, last))
    x = away(pts); on = np.array(sorted({*map(float, x), *map(float, pts)})); f = rnd.choice([.5, 1.0, 1.25, 2.0]); r = rnd.choice([0, 1, 2])
    xf = np.array([v for v in x if all(abs(v - p * f) > .6 for p in pts)] or [999.25])
    for name, work, bases in [
        ("calc", lambda s, b: s.calc(b), x), ("calc factor", lambda s, b: s.calc(b, factor=f), xf), ("calc rounded", lambda s, b: s.calc(b, round_base_decimals=r), x),
        ("calc factor rounded", lambda s, b: s.calc(b, factor=f, round_base_decimals=r), xf),
        ("marginal_rates", lambda s, b: s.marginal_rates(b), x), ("marginal_rates factor", lambda s, b: s.marginal_rates(b, factor=f, round_base_decimals=r), xf),
        ("rate_from_tax_base", lambda s, b: s.rate_from_tax_base(b), x), ("rate_from_bracket_indice", lambda s, b: s.rate_from_bracket_indice(s.bracket_indices(b)), x), ("threshold_from_tax_base", lambda s, b: s.threshold_from_tax_base(b), x)]:
        if bases.min() < min(pts) * (f if "factor" in name else 1) and name not in ("calc", "calc factor", "calc rounded", "calc factor rounded"): bases = bases[bases > min(pts) * (f if "factor" in name else 1) + .6]
        if not len(bases): continue
        tol = 10 ** -r * 4 if "rounded" in name else 1e-3
        check(name + " | hair", attempt(lambda: work(c(), bases)), attempt(lambda: work(h(), bases)), (rows, bases), tol)
        check(name + " | without", attempt(lambda: work(c(), on if "factor" not in name else bases)), attempt(lambda: work(l(), on if "factor" not in name else bases)), (rows,), 1e-9)
    check("bracket_indices | hair", c().bracket_indices(x), h().bracket_indices(x), (rows, x))
    if zero:
        check("inverse | hair", attempt(lambda: c().inverse().calc(x)), attempt(lambda: h().inverse().calc(x)), rows)
        check("inverse | without", attempt(lambda: c().inverse().calc(on)), attempt(lambda: l().inverse().calc(on)), rows, 1e-9)
        gross = np.array([1.0, 50.5, 160.25, 900.0]); check("inverse gives the gross back", attempt(lambda: c().inverse().calc(gross - c().calc(gross))), gross, rows)
    check("to_average | without", attempt(lambda: c().to_average().calc(on)), attempt(lambda: l().to_average().calc(on)), rows, 1e-9)
    if len(pts) > 1 and len([1 for t, _ in rows if t == pts[-1]]) == 1: check("to_average | hair" + (", first threshold shared" if rows[1][0] == pts[0] else ""), attempt(lambda: c().to_average().calc(x)), attempt(lambda: h().to_average().calc(x)), (rows, x))
    check("to_average to_marginal", attempt(lambda: c().to_average().to_marginal().calc(x)), attempt(lambda: l().to_average().to_marginal().calc(x)), rows, 1e-9)
    # combining
    low = rnd.choice([*pts, 0, 0, rnd.randint(-250, 250)]); high = rnd.choice([False, None, *[p for p in [*pts, 0, 60, 210] if p >= low]]); extra = rnd.choice([.01, .3])
    def combine(s): s.combine_bracket(extra, low, high); return s
    if high is not None:
        check("combine_bracket | hair", attempt(lambda: combine(c()).calc(x)), attempt(lambda: combine(h()).calc(x)), (rows, low, high))
        check("combine_bracket | without", attempt(lambda: combine(c()).calc(on)), attempt(lambda: combine(l()).calc(on)), (rows, low, high), 1e-9)
    else:
        got = attempt(lambda: combine(c()).calc(on)); count["combine_bracket with a limit of None"] += 1
        if isinstance(got, str): bad["combine_bracket with a limit of None"].append((rows, low, got))
    _, orow, ohair, olast, _ = make("zero" if zero else None)
    def add(a, b): a.add_tax_scale(b); return a
    check("add_tax_scale | hair", attempt(lambda: add(c(), build(M, orow)).calc(x)), attempt(lambda: add(h(), build(M, ohair)).calc(x)), (rows, orow))
    check("add_tax_scale | without", attempt(lambda: add(c(), build(M, orow)).calc(on)), attempt(lambda: add(l(), build(M, olast)).calc(on)), (rows, orow), 1e-9)
    if zero and all(t >= 0 for t, _ in orow):
        check("add_tax_scale is a sum", attempt(lambda: add(c(), build(M, orow)).calc(on)), c().calc(on) + build(M, orow).calc(on), (rows, orow), 1e-9)
        check("combine_tax_scales is a sum", attempt(lambda: combine_tax_scales({"a": c(), "b": build(M, orow)}).calc(on)), c().calc(on) + build(M, orow).calc(on), (rows, orow), 1e-9)
    for name, work in [("multiply_rates", lambda s: s.multiply_rates(1.5)), ("multiply_rates copy", lambda s: s.multiply_rates(1.5, inplace=False)), ("multiply_thresholds", lambda s: s.multiply_thresholds(1.5)), ("multiply_thresholds copy", lambda s: s.multiply_thresholds(1.5, inplace=False)),
                       ("multiply_thresholds rounded", lambda s: s.multiply_thresholds(.013, decimals=0)), ("scale_tax_scales", lambda s: s.scale_tax_scales(2.0)), ("copy", lambda s: s.copy())]:
        a, b = work(c()), work(l()); check(name + " | without", a.calc(on + .07), b.calc(on + .07), rows, 1e-9); check(name + " keeps every bracket", [len(a.thresholds), len(a.rates)], [len(rows)] * 2, rows)
    t = rnd.choice(pts); k = max(j for j, q in enumerate(rows) if q[0] == t); a, b = c(), h(); a.add_bracket(t, .07); b.add_bracket(hair[k][0], .07); check("add_bracket | hair", a.calc(x), b.calc(x), (rows, t))
    check("to_dict | without", list(c().to_dict().items()) == list(l().to_dict().items()), True, rows)
    check("repr lines", len(repr(c()).splitlines()), 2 * len(rows), rows)
    # amounts
    pts, rows, hair, last, merged = make(rnd.choice([None, "low"]), (0, 1, 3, 7.5, -2)); x = away(pts); on = np.array(sorted({*map(float, x), *[float(p) for p in pts if np.isfinite(p)]}))
    for right in (False, True):
        S = SingleAmountTaxScale
        check("single amount calc | hair", build(S, rows).calc(x, right=right), build(S, hair).calc(x, right=right), rows); check("single amount calc | without", build(S, rows).calc(on, right=right), build(S, last).calc(on, right=right), rows)
    A = MarginalAmountTaxScale
    check("marginal amount calc | hair", build(A, rows).calc(x), build(A, hair).calc(x), rows); check("marginal amount calc | merged", build(A, rows).calc(on), build(A, merged).calc(on), rows)
    check("marginal amount to_dict", list(build(A, rows).to_dict().values()), [v for _, v in merged], rows); check("single amount to_dict", list(build(S, rows).to_dict().values()), [v for _, v in last], rows)
    s = build(S, rows).copy(); check("amount copy", s.calc(on), build(S, rows).calc(on), rows)
    # average rates must raise rather than answer
    pts, rows, *_ = make("zero"); L = build(LinearAverageRateTaxScale, rows)
    if len(rows) > len(pts):
        for name, work in (("calc", lambda: L.calc(np.array([1.0]))), ("to_marginal", L.to_marginal)):
            count["average rate " + name + " raises"] += 1
            if not str(attempt(work)).startswith("ValueError"): bad["average rate " + name + " raises"].append((rows, attempt(work)))
for name in sorted(count): print(f"{name}: {count[name]} compared, {len(bad[name])} differ")
for name, cases in bad.items():
    for case in cases[:3]: print("  ", name, "|", str(case)[:700])
