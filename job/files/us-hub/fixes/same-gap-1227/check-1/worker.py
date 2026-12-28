"""One change at one commit: the amount for every true family and every entry form. Writes a small .npy on the runner; nothing of it is brought back."""
import collections, itertools, os, sys, time, traceback
import numpy as np
F, PRN, OUT, TREE = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
sys.path.insert(0, F)
import homes as H
from policyengine_us import CountryTaxBenefitSystem, Simulation
from policyengine_core.enums import Enum
T0 = time.time()
SYSTEM = CountryTaxBenefitSystem()
V = SYSTEM.variables
PLURAL = {e.key: e.plural for e in SYSTEM.entities}
# What policyengine.org's API stores for a blank: every input without a formula, at its default, under the year. These three stop every
# calculation on main (reported on 27 December), so they are left out.
STOP = {"social_security_retirement_data_year", "social_security_retirement_data_year_reported", "social_security_retirement_data_year_age"}
FILL = collections.defaultdict(dict)
for name, v in V.items():
    if v.is_input_variable() and v.definition_period in ("year", "month", "eternity") and name not in STOP:
        if v.value_type is Enum:
            FILL[PLURAL[v.entity.key]][name] = v.default_value.name
        elif isinstance(v.default_value, (int, float, bool)):
            FILL[PLURAL[v.entity.key]][name] = v.default_value
print("loaded", round(time.time() - T0), "s, inputs to fill", sum(map(len, FILL.values())), flush=True)
VAR = H.PR[PRN][0]
ENTITY = V[VAR].entity.key


def amounts(homes, filled, months=("01", "11"), every=False):
    s = H.situation(PRN, homes)
    if filled:
        for plural, blanks in FILL.items():
            groups = s.get(plural)
            if not groups:
                continue
            entered = {n for g in groups.values() for n in g}
            # The builder gives everybody the default once one member of the run has the entry, so one member is enough.
            for g in (groups.values() if every else itertools.islice(groups.values(), 1)):
                for n, x in blanks.items():
                    if n not in entered:
                        g[n] = {H.Y: x}
    sim = Simulation(situation=s)
    owner = [int(k[1:].rstrip("MXCDG")) for k in s["people"]] if ENTITY == "person" else [int(k[1:].split("_")[0]) for k in s["spm_units"]]
    def one(period):
        x = np.asarray(sim.calculate(VAR, period), dtype=float)
        assert len(x) == len(owner), (len(x), len(owner))
        return np.bincount(owner, weights=x, minlength=len(homes))
    if V[VAR].definition_period == "year" or not months:
        return one(H.Y)
    return 9 * one(f"{H.Y}-{months[0]}") + 3 * one(f"{H.Y}-{months[1]}")


if __name__ == "__main__":
    rows = list(H.entries(PRN))
    limit = int(os.environ.get("LIMIT", "0"))
    if limit:
        rows = rows[::max(len(rows) // limit, 1)]
    result = np.full((2, len(rows)), np.nan)
    failed = collections.Counter()
    for filled in (False, True):
        pools = collections.defaultdict(list)
        for i, (f, e) in enumerate(rows):
            pools[H.signature(PRN, f, e, filled)].append(i)
        for sig, idx in pools.items():
            for k in range(0, len(idx), 1500):
                part = idx[k:k + 1500]
                try:
                    result[int(filled), part] = amounts([rows[i] for i in part], filled)
                except Exception as x:
                    failed[f"{type(x).__name__}: {str(x)[:300]}"] += 1
                    if len(failed) < 3:
                        traceback.print_exc()
        print("filled" if filled else "blank", len(pools), "pools", round(time.time() - T0), "s", flush=True)
    for m, n in failed.items():
        print("POOL FAILED", n, m, flush=True)
    np.save(OUT, result)
