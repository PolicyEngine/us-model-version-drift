"""Repeated, infinite and unordered thresholds in the US and UK files, at every date they name."""
import math, warnings, collections
warnings.simplefilter("ignore")
from policyengine_core.parameters import ParameterScale, load_parameter_file, uprate_parameters
PATHS = {"US": "/w/us-hub/fixes/ctc-related-1221/ws/repo/policyengine_us/parameters",
         "UK": "/w/uk/policyengine_uk/parameters"}
def value(b, d):
    return next((b.children[k](d) for k in ("amount", "average_rate", "rate") if k in b.children and b.children[k](d) is not None), None)
def dates(s):
    return sorted({e.instant_str for b in s.brackets for p in b.children.values() for e in getattr(p, "values_list", [])} - {"0000-01-01"} | {"0001-01-01"})
for tag, path in PATHS.items():
    root = load_parameter_file(path, "")
    scales = [d for d in root.get_descendants() if isinstance(d, ParameterScale)]
    kinds = collections.Counter(); low = collections.Counter(); shared = collections.defaultdict(set); types = collections.Counter()
    loaded = {}
    for s in scales:
        types[repr(s.metadata.get("type"))] += 1
        for d in dates(s):
            rows = [(b.threshold(d), i) for i, b in enumerate(s.brackets) if "threshold" in b.children and b.threshold(d) is not None and value(b, d) is not None]
            loaded[s.name, d] = [t for t, _ in rows]
            for t, n in collections.Counter(t for t, _ in rows).items():
                if n > 1: shared[t if not math.isfinite(t) else "finite"].add(s.name)
            if any(t == -math.inf for t, _ in rows):
                low[(type(s(d)).__name__, sum(t == -math.inf for t, _ in rows))] += 1
            if any(not isinstance(t, (int, float)) for t, _ in rows): kinds["not a number " + s.name] += 1
    print("==", tag, "scales", len(scales), "declared types", dict(types))
    print("  shared thresholds at any date in the files:", {k: (len(v), sorted(v)[:8]) for k, v in shared.items()})
    print("  reads with a bracket from -inf, by (kind, brackets there):", dict(low), "other:", dict(kinds))
    rates = [s.name for s in scales for d in dates(s) if type(s(d)).__name__ != "SingleAmountTaxScale" and any(t == -math.inf for t in loaded[s.name, d])]
    print("  not single_amount and from -inf:", len(set(rates)), sorted(set(rates))[:40])
    # Does uprating make two brackets of a file meet or swap order?
    try:
        uprate_parameters(root)
    except Exception as e:
        print("  uprating stopped:", type(e).__name__, str(e)[:200])
    swapped = set(); met = set()
    for s in scales:
        files = {i: None for i in range(len(s.brackets))}
        for d in sorted(set(dates(s)) | {"2026-06-01", "2030-01-01", "2035-06-01"}):
            now = [b.threshold(d) if "threshold" in b.children and value(b, d) is not None else None for b in s.brackets]
            before = [d0 for (n, d0) in loaded if n == s.name and d0 <= d]
            if not before: continue
            last = max(before)
            then = [b.threshold(last) if "threshold" in b.children else None for b in s.brackets]
            for i in range(len(now)):
                for j in range(i):
                    if None in (now[i], now[j], then[i], then[j]) or math.isinf(now[i]) or math.isinf(now[j]): continue
                    if now[i] == now[j]: met.add((s.name, d))
                    if (then[i] - then[j]) * (now[i] - now[j]) < 0: swapped.add((s.name, d))
    print("  after uprating: brackets that meet", len(met), sorted(met)[:6], "that swap order", len(swapped), sorted(swapped)[:6])
