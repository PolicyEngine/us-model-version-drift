"""Describe every US and UK scale at every date its files name, then random tables, one line each.

Run once with Core's main branch and once with the change; equal files mean equal answers.
"""
import json, math, random, sys, warnings
import numpy as np
warnings.simplefilter("ignore")
np.seterr(all="ignore")
from policyengine_core.parameters import ParameterScale, interpolate_parameters, load_parameter_file, uprate_parameters
from policyengine_core import periods
out = open(sys.argv[1], "w")
PATHS = {"US": "/w/us-hub/fixes/ctc-related-1221/ws/repo/policyengine_us/parameters",
         "UK": "/w/uk/policyengine_uk/parameters"}
def attempt(work):
    try:
        return repr(work())
    except Exception as e:
        return type(e).__name__
def describe(scale, day):
    try:
        s = scale(day)
    except ValueError as e:
        return "ValueError " + str(e)
    values = list(getattr(s, "rates", getattr(s, "amounts", None)))
    finite = sorted({float(t) for t in s.thresholds if math.isfinite(t)})
    bases = np.array(sorted({b for t in finite for b in (t - 1, t, t + 1)} | {-10.0, 0.0, 1e3, 12345.67, 1e6, 1e9}))
    parts = [type(s).__name__, repr(s.thresholds), repr(values), repr(s)]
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
def backdate(root):
    first = periods.instant("2015-01-01")
    for p in root.get_descendants():
        if hasattr(p, "values_list") and p.values_list and p.values_list[-1].instant_str > "2015-01-01":
            stop = periods.instant(p.values_list[-1].instant_str).offset(-1, "day")
            p.update(start=first, stop=stop, value=p.values_list[-1].value)
for tag, path in PATHS.items():
    root = load_parameter_file(path, "")
    for stage in ("loaded", "uprated", "backdated"):
        if stage == "uprated":
            interpolate_parameters(root); uprate_parameters(root)
        if stage == "backdated":
            backdate(root)
        scales = [d for d in root.get_descendants() if isinstance(d, ParameterScale)]
        for s in scales:
            for d in days(s):
                print("TREE", tag, stage, s.name, d, describe(s, d), file=out)
        if stage == "backdated":
            copied = root.clone()
            for s in [d for d in copied.get_descendants() if isinstance(d, ParameterScale)]:
                print("TREE", tag, "cloned", s.name, "2026-01-01", describe(s, "2026-01-01"), file=out)
# the review's random files
rnd = random.Random(864); inf = math.inf
S = "2015-01-01"; dates = [S, "2016-07-01", "2018-01-01", "2020-04-06", "2024-01-01"]
reads = dates + ["2014-12-31", "2015-06-01", "2017-01-01", "2019-12-31", "2020-04-05", "2030-01-01"]
kinds = [("marginal_rate", "rate"), ("single_amount", "amount"), ("marginal_amount", "amount"), ("linear_average_rate", "average_rate"), (None, "rate"), (None, "amount")]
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
    s = ParameterScale("r", {"brackets": brs, "metadata": {"type": kind}}, "r.yaml")
    for d in reads:
        rows = [b.get_at_instant(d)._children for b in s.brackets]
        low = sum(r.get("threshold") == -inf and any(k in r for k in ("amount", "rate", "average_rate")) for r in rows)
        print("RANDOM", i, d, "low", low, describe(s, d), file=out)
out.close()
