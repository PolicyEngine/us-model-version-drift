"""Close every band of the US and UK scales and compare with a hair-wide band; then thresholds at minus infinity."""
import math, sys, warnings
import numpy as np
warnings.simplefilter("ignore")
from policyengine_core.parameters import ParameterScale, interpolate_parameters, load_parameter_file, uprate_parameters
inf = math.inf
PATHS = {"US": "/w/us-hub/fixes/ctc-related-1221/ws/repo/policyengine_us/parameters",
         "UK": "/w/uk/policyengine_uk/parameters"}
KEYS = ("amount", "average_rate", "rate")
def value(b, D): return next((b.children[k](D) for k in KEYS if k in b.children and b.children[k](D) is not None), None)
def current(s, D):
    rows = [(i, b.children["threshold"](D), value(b, D)) for i, b in enumerate(s.brackets) if "threshold" in b.children]
    return [r for r in rows if isinstance(r[1], (int, float)) and r[2] is not None]
def close_all(tag, root, D):
    # The UK model's own National Insurance classes keep their first bracket at 0, so a reform can't move it.
    scales = [d for d in root.get_descendants() if isinstance(d, ParameterScale)]
    if tag == "UK system": scales = [s for s in scales if type(s) is ParameterScale]
    bad = {}; n = kept = 0; unsorted = []; triples = 0
    for s0 in scales:
        cur = current(s0, D); order = sorted(cur, key=lambda c: c[1])
        if [c[0] for c in order] != [c[0] for c in cur]: unsorted.append(s0.name)
        single = str(s0.metadata.get("type", "")).strip() == "single_amount"
        if not single and not all("rate" in b.children for b in s0.brackets): continue
        def compare(moves, target):
            """moves: brackets that end at the target, lowest first."""
            s = s0.clone(); eps = max(1e-6, abs(target) * 1e-9)
            home = [k for k, m in enumerate(moves) if dict((c[0], c[1]) for c in cur)[m] == target][0]
            for m in moves: s[m].threshold.update(start=D, value=target)
            zero = s(D)
            for k, m in enumerate(moves): s[m].threshold.update(start=D, value=target + (k - home) * eps)
            near = s(D); w = len(moves) * eps
            xs = np.array([target + 2 * w + 1e-3, target + 1.0, target * 2 + 100.0, target + 1e6, target - 2 * w - 1e-3])
            ok = np.allclose(zero.calc(xs).astype(float), near.calc(xs).astype(float), atol=1e-2, rtol=1e-6) and len(zero.thresholds) == len(near.thresholds)
            name = "rates" if hasattr(zero, "rates") else "amounts"
            ok = ok and list(getattr(zero, name)) == list(getattr(near, name))  # every bracket sits where the hair-wide one does
            if not ok: bad.setdefault(s0.name, []).append((moves, target))
        finite = [c for c in order if math.isfinite(c[1])]
        for lo, hi in zip(order, order[1:]):
            if not (math.isfinite(lo[1]) and math.isfinite(hi[1])) or lo[1] == hi[1]: continue
            for target in (hi[1], lo[1]):
                compare([lo[0], hi[0]], target); n += 1
        for a, b, c in zip(finite, finite[1:], finite[2:]):
            if len({a[1], b[1], c[1]}) == 3:
                for target in (a[1], b[1], c[1]): compare([a[0], b[0], c[0]], target); triples += 1
    print(f"{tag} at {D}: scales {len(scales)}, not ascending {unsorted}, pairs closed {n}, three brackets closed {triples}, wrong {sum(map(len, bad.values()))} in {list(bad)[:10]}", flush=True)
    return scales
if "system" in sys.argv:
    from policyengine_uk import CountryTaxBenefitSystem
    root = CountryTaxBenefitSystem().parameters
    for day in ("2026-06-01", "2035-06-01"): close_all("UK system", root, day)
    sys.exit()
for tag, path in PATHS.items():
    root = load_parameter_file(path, "")
    scales = close_all(tag, root, "2026-06-01")
    n = wrong = other = 0
    for s0 in scales:
        cur = sorted(current(s0, "2026-06-01"), key=lambda c: c[1])
        if len(cur) < 2 or cur[0][1] != -inf or not math.isfinite(cur[1][1]): continue
        if str(s0.metadata.get("type", "")).strip() != "single_amount": other += 1; continue
        x = np.array([cur[1][1] - 0.5]); s = s0.clone()
        s[cur[1][0]].threshold.update(start="2026-06-01", value=-1e15); near = s("2026-06-01").calc(x)[0]
        s[cur[1][0]].threshold.update(start="2026-06-01", value=-inf); zero = s("2026-06-01").calc(x)[0]; n += 1; wrong += bool(zero != near)
    print(f"{tag}: single amounts from minus infinity {n}, wrong when the second bracket joins the first {wrong}; other kinds from minus infinity {other}")
    if tag == "US":
        D = "2026-06-01"; la = root.gov.states.la.tax.income.credits.school_readiness.rate
        print("Louisiana school readiness, ratings 1-5, current law", la(D).calc(np.array([1, 2, 3, 4, 5])), "listed", [b.threshold(D) for b in la.brackets])
        for t in (4.0001, 4):
            la[0].threshold.update(start=D, value=t); print("  5-star 200% rate from rating", t, la(D).calc(np.array([1, 2, 3, 4.001, 5])))
        root = load_parameter_file(path, "")
    if tag == "UK": continue  # The UK model builds its indices in code: see rp_systems.py.
    interpolate_parameters(root); uprate_parameters(root)
    close_all(tag + " uprated", root, "2035-06-01")
