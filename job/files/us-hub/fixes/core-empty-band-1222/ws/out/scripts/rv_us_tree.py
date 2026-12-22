"""Every US scale at every date it names: before = after. Then close each band and compare with a hair-wide one."""
import warnings, math, numpy as np, collections
warnings.simplefilter("ignore")
import rv_common
from policyengine_core.parameters import ParameterScale, load_parameter_file, uprate_parameters
Base = rv_common.beside()
root = load_parameter_file("/w/us-hub/fixes/ctc-related-1221/ws/repo/policyengine_us/parameters", "")
def desc(s): return type(s).__name__, list(s.thresholds), list(getattr(s, "rates", getattr(s, "amounts", None)))
def run(tag):
    scales = [d for d in root.get_descendants() if isinstance(d, ParameterScale)]
    same = 0; diff = []; raised = []
    for s in scales:
        b = rv_common.as_base(Base, s)
        ds = {e.instant_str for br in s.brackets for p in br.children.values() for e in getattr(p, "values_list", [])} | {"2014-01-01", "2026-01-01", "2035-06-01"}
        for d in ds:
            def r(x):
                try: return desc(x(d))
                except ValueError as e: return str(e)
            h, o = r(s), r(b)
            if repr(h) == repr(o): same += 1; (raised.append((s.name, d)) if isinstance(h, str) else None)
            else: diff.append((s.name, d, h, o))
    print(f"US {tag}: scales {len(scales)} reads the same {same}, differ {len(diff)} {diff[:5]}, both raise {len(raised)} {raised[:5]}", flush=True)
    return scales
scales = run("as loaded")
try:
    uprate_parameters(root); run("after uprate_parameters")
except Exception as e: print("uprate failed", type(e).__name__, str(e)[:300])
unsorted = []; bad = []; n = 0; neg = []
D = "2026-01-01"
for s0 in scales:
    try: cur = [(i, b.threshold(D), next((b.children[k](D) for k in ("amount", "average_rate", "rate") if k in b.children), None)) for i, b in enumerate(s0.brackets) if "threshold" in b.children]
    except Exception as e: continue
    cur = [c for c in cur if isinstance(c[1], (int, float)) and c[2] is not None]
    order = sorted(cur, key=lambda c: c[1])
    if [c[0] for c in order] != [c[0] for c in cur]: unsorted.append(s0.name)
    if not all("rate" in b.children for b in s0.brackets) and s0.metadata.get("type", "").strip() != "single_amount": continue
    for lo, hi in zip(order, order[1:]):
        if not (math.isfinite(lo[1]) and math.isfinite(hi[1])) or lo[1] == hi[1]: continue
        for mover, target in ((lo[0], hi[1]), (hi[0], lo[1])):
            s = s0.clone(); up = mover == lo[0]; eps = max(1e-6, abs(target) * 1e-9)
            try:
                s[mover].threshold.update(start=D, value=target); zero = s(D)
                s[mover].threshold.update(start=D, value=target - eps if up else target + eps); near = s(D)
                xs = np.array([target + 2 * eps + 1e-3, target + 1.0, target * 2 + 100.0, target + 1e6])
                a, b = zero.calc(xs), near.calc(xs); n += 1
                if not np.allclose(a.astype(float), b.astype(float), atol=1e-2, rtol=1e-6): bad.append((s0.name, mover, target, a.tolist(), b.tolist()))
            except Exception as e: bad.append((s0.name, mover, target, type(e).__name__ + str(e)[:80]))
print("US unsorted finite scales in 2026:", len(unsorted), unsorted[:20])
print("US bands closed", n, "differ from the hair-wide band", len(bad)); [print("  ", b) for b in bad[:15]]
