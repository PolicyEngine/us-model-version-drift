"""Say everything a scale answers at a date, as one line of text."""
import math, warnings
import numpy as np
warnings.simplefilter("ignore")
np.seterr(all="ignore")
def attempt(work):
    try:
        return repr(work())
    except Exception as e:
        return type(e).__name__
def describe(scale, day):
    try:
        s = scale(day)
    except ValueError as e:
        return "ValueError " + repr(str(e))
    values = list(getattr(s, "rates", getattr(s, "amounts", None)))
    finite = sorted({float(t) for t in s.thresholds if math.isfinite(t)})
    bases = np.array(sorted({b for t in finite for b in (t - 1, t, t + 1)} | {-10.0, 0.0, 1e3, 12345.67, 1e6, 1e9}))
    parts = [type(s).__name__, repr(s.thresholds), repr(values), repr(repr(s))]
    if len(s.thresholds):
        parts.append(attempt(lambda: np.asarray(s.calc(bases)).tolist()))
        if hasattr(s, "marginal_rates"):
            parts.append(attempt(lambda: s.marginal_rates(bases).tolist()))
            parts.append(attempt(lambda: s.calc(bases, round_base_decimals=2).tolist()))
        if hasattr(s, "rates"):
            parts.append(attempt(lambda: s.bracket_indices(bases).tolist()))
        parts.append(attempt(s.to_dict))
        for name in ("inverse", "to_average", "to_marginal"):
            if hasattr(s, name):
                try:
                    o = getattr(s, name)(); parts.append(repr((o.thresholds, o.rates)))
                except Exception as e:
                    parts.append(type(e).__name__)
        if type(s).__name__ == "MarginalRateTaxScale":
            both = type(s)(); both.add_bracket(0, 0)
            try:
                both.add_tax_scale(s); parts.append(repr((both.thresholds, both.rates)))
            except Exception as e:
                parts.append(type(e).__name__)
    return " | ".join(parts)
def days(s):
    return sorted({e.instant_str for b in s.brackets for p in b.children.values() for e in getattr(p, "values_list", [])} - {"0000-01-01"} | {"0001-01-01", "2014-01-01", "2026-01-01", "2035-06-01"})
