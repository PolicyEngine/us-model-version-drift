import math, sys, warnings, numpy as np
warnings.simplefilter("ignore")
from policyengine_core.parameters import ParameterScale, load_parameter_file
D = "2026-06-01"; inf = math.inf
US = "/w/us-hub/fixes/ctc-related-1221/ws/repo/policyengine_us/parameters"
UK = "/w/uk/policyengine_uk/parameters"
def desc(s): return type(s).__name__, list(s.thresholds), list(getattr(s, "rates", getattr(s, "amounts", None)))
def value(b): return next((b.children[k](D) for k in ("amount", "average_rate", "rate") if k in b.children), None)
def close_all(tag, root):
    scales = [d for d in root.get_descendants() if isinstance(d, ParameterScale)]; unsorted = []; bad = {}; n = 0; reps = [s.name for s in scales if s._file_duplicates]
    for s0 in scales:
        cur = [(i, b.children["threshold"](D), value(b)) for i, b in enumerate(s0.brackets) if "threshold" in b.children]
        cur = [c for c in cur if isinstance(c[1], (int, float)) and c[2] is not None]; order = sorted(cur, key=lambda c: c[1])
        if [c[0] for c in order] != [c[0] for c in cur]: unsorted.append(s0.name)
        single = str(s0.metadata.get("type", "")).strip() == "single_amount"
        if not single and not all("rate" in b.children for b in s0.brackets): continue
        for lo, hi in zip(order, order[1:]):
            if not (math.isfinite(lo[1]) and math.isfinite(hi[1])) or lo[1] == hi[1]: continue
            for mover, target in ((lo[0], hi[1]), (hi[0], lo[1])):
                s = s0.clone(); eps = max(1e-6, abs(target) * 1e-9)
                s[mover].threshold.update(start=D, value=target); zero = s(D)
                s[mover].threshold.update(start=D, value=target - eps if mover == lo[0] else target + eps); near = s(D)
                xs = np.array([target + 2 * eps + 1e-3, target + 1.0, target * 2 + 100.0, target + 1e6]); n += 1
                if not np.allclose(zero.calc(xs).astype(float), near.calc(xs).astype(float), atol=1e-2, rtol=1e-6): bad.setdefault(s0.name, []).append((mover, target))
    print(f"{tag}: scales {len(scales)}, repeated in file {reps}, not ascending {unsorted}, bands closed {n}, wrong {sum(map(len, bad.values()))} in {list(bad)[:10]}", flush=True)
    return scales
us = load_parameter_file(US, ""); uk = load_parameter_file(UK, "")
scales = close_all("US", us); close_all("UK", uk)
la = us.gov.states.la.tax.income.credits.school_readiness.rate
print("Louisiana school readiness, ratings 1-5, current law", la(D).calc(np.array([1, 2, 3, 4, 5])))
for t in (4.0001, 4):
    la[0].threshold.update(start=D, value=t); print("  5-star 200% rate starting at rating", t, la(D).calc(np.array([1, 2, 3, 4.001, 5])))
# -inf
n = wrong = 0; eg = []
for s0 in scales:
    if str(s0.metadata.get("type", "")).strip() != "single_amount": continue
    cur = sorted([(b.children["threshold"](D), i, value(b)) for i, b in enumerate(s0.brackets) if "threshold" in b.children and isinstance(b.children["threshold"](D), (int, float)) and value(b) is not None])
    if len(cur) < 2 or cur[0][0] != -inf or not math.isfinite(cur[1][0]): continue
    s = s0.clone(); x = np.array([cur[1][0] - 0.5])
    s[cur[1][1]].threshold.update(start=D, value=-1e15); near = s(D).calc(x)[0]
    s[cur[1][1]].threshold.update(start=D, value=-inf); zero = s(D).calc(x)[0]; n += 1
    if zero != near: wrong += 1; eg.append((s0.name, "moved to -1e15 gives", near, "moved to -inf gives", zero))
print("US single_amount scales whose first band runs from -inf:", n, "wrong when the second is moved onto it:", wrong); [print("  ", e) for e in eg[:4]]
# interpolated tables
p = us.gov.ed.student_loans.income_contingent_repayment.income_percentage_factor.single
rows = [(b.threshold(D), b.amount(D)) for b in p.brackets]; print("ICR factor rows", rows[:4])
for i in (1,):
    hi = rows[i + 1][0]; x = np.linspace(rows[i - 1][0], hi - 1, 4)
    for t in (hi - 1e-6, hi):
        q = p.clone(); q[i].threshold.update(start=D, value=t); r = q(D); print("  row", i, "moved to", t, "factor at", x.round(0), np.interp(x, r.thresholds, r.amounts).round(4))
# keep a zero-width band instead: do the scale methods agree?
from policyengine_core.taxscales import MarginalRateTaxScale, SingleAmountTaxScale
a, b = MarginalRateTaxScale(), MarginalRateTaxScale(); a.thresholds, a.rates = [0, 0, 125140], [.2, .4, .45]; b.thresholds, b.rates = [0, 125140], [.4, .45]
x = np.array([0., 1, 50_000, 125_140, 200_000]); print("zero-width kept: calc equal", np.array_equal(a.calc(x), b.calc(x)), "marginal_rates equal", np.array_equal(a.marginal_rates(x), b.marginal_rates(x)))
a, b = SingleAmountTaxScale(), SingleAmountTaxScale(); a.thresholds, a.amounts = [0, 0, 50], [3, 7, 9]; b.thresholds, b.amounts = [0, 50], [7, 9]; x = np.array([-1., 0, 1, 50, 60])
print("  single amount equal", [np.array_equal(a.calc(x, right=r), b.calc(x, right=r)) for r in (False, True)])
