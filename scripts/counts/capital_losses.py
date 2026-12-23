"""How many people in a US data file have a capital loss? Totals only, in the file's own weights and dollars.

    python capital_losses.py FILE.h5 OUT.json
    python capital_losses.py --selftest

Keep it beside census_dependents.py: it uses that script's table reader. Reads every person column with "capital_gain" or
"capital_loss" in its name. For each: records and weighted people below zero, above zero, at zero and blank, and the weighted dollars.
"""
import json, sys
import h5py, numpy as np
from census_dependents import Table, number

ASKED = ("short_term_capital_gains", "long_term_capital_gains_before_response")


def count(path):
    with h5py.File(path, "r") as f:
        H, T = Table(f, "household"), Table(f, "person")
        need = [c for c in ("household_id", "household_weight") if c not in H] + [c for c in ("person_household_id",) if c not in T]
        if need: raise SystemExit(f"columns missing from this file: {need}")
        ids, weights = [], []
        for _, h in H.read(["household_id", "household_weight"]): ids.append(h["household_id"].astype(np.int64)); weights.append(number(h["household_weight"]))
        ids, weights = np.concatenate(ids), np.concatenate(weights); order = np.argsort(ids); ids, weights = ids[order], weights[order]
        if (np.diff(ids) == 0).any(): raise SystemExit("a household is listed twice")
        cols = sorted(c for c in T.spot if "capital_gain" in c or "capital_loss" in c); acc = {c: np.zeros((4, 3)) for c in cols}; low = dict.fromkeys(cols, 0.0); people = np.zeros(2)
        for _, p in T.read(["person_household_id", *cols]):
            key = p["person_household_id"].astype(np.int64); at = np.minimum(np.searchsorted(ids, key), len(ids) - 1)
            if (ids[at] != key).any(): raise SystemExit("a person's household is not in the household table")
            w = weights[at]; people += (len(key), w.sum())
            for c in cols:
                v = number(p[c])
                for i, m in enumerate((v < 0, v > 0, v == 0, np.isnan(v))): acc[c][i] += (m.sum(), w[m].sum(), (np.nan_to_num(v[m]) * w[m]).sum())
                if (v < 0).any(): low[c] = min(low[c], float(np.nanmin(v)))
    names = ("below zero", "above zero", "zero", "blank")
    return {"households": len(ids), "people": int(people[0]), "weighted_people_m": round(people[1] / 1e6, 3), "missing": [c for c in ASKED if c not in cols],
            "columns": {c: {**{n: {"records": int(a[0]), "weighted_people": round(float(a[1])), "weighted_dollars": round(float(a[2]))} for n, a in zip(names, acc[c])}, "lowest_value": low[c]} for c in cols}}


def selftest():
    import tempfile
    h = np.array([(9, 10.0), (2, 20.0)], [("household_id", "i8"), ("household_weight", "f8")])
    p = np.array([(2, -3000.0, 50.0), (9, 0.0, np.nan), (9, -1.0, 0.0), (2, 7.0, -4.0)], [("person_household_id", "i8"), ("short_term_capital_gains", "f8"), ("long_term_capital_gains_before_response", "f8")])
    with tempfile.TemporaryDirectory() as t:
        with h5py.File(f"{t}/x.h5", "w") as f: f["household/table"] = h; f["person/table"] = p
        r = count(f"{t}/x.h5")
    s, l = (r["columns"][c] for c in ASKED)
    assert s["below zero"] == {"records": 2, "weighted_people": 30, "weighted_dollars": -60010} and s["above zero"]["weighted_dollars"] == 140 and s["lowest_value"] == -3000, s
    assert l["below zero"] == {"records": 1, "weighted_people": 20, "weighted_dollars": -80} and l["blank"]["records"] == 1 and r["missing"] == [] and r["people"] == 4, l
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]: selftest(); sys.exit()
    if len(sys.argv) != 3: raise SystemExit(__doc__)
    r = count(sys.argv[1]); json.dump(r, open(sys.argv[2], "w"), indent=1); print(json.dumps(r, indent=1))
