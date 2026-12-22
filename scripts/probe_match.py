"""Do two published US national builds share survey ids? Totals and shares only (PolicyEngine/microcosm#2105).

    python -I -B probe_match.py CERTIFIED.h5 DENSE.h5
"""
import sys
import numpy as np, pandas as pd

KEYS = ["person_household_id", "person_tax_unit_id", "person_source_id", "person_support_clone_index", "tax_unit_role_input"]


def load(path, extra=()):
    with pd.HDFStore(path, "r") as s:
        have = list(s.select("person", start=0, stop=1).columns)
        print(path, "tables", s.keys(), "person columns", len(have))
        columns = KEYS + [c for c in extra if c in have]
        p = s.select("person", columns=columns)
        h = s.select("household", columns=["household_id", "household_source_id", "household_weight"]).set_index("household_id")
    p["hs"] = p.person_household_id.map(h.household_source_id)
    p["w"] = p.person_household_id.map(h.household_weight).astype(float)
    return p, have


if __name__ == "__main__":
    extra = ["age", "is_female", "is_male", "sex", "employment_income_before_lsr", "social_security_retirement"]
    a, cols_a = load(sys.argv[1], extra)
    b, cols_b = load(sys.argv[2], extra)
    print("person columns only in the first:", sorted(set(cols_a) - set(cols_b)))
    print("person columns only in the second:", sorted(set(cols_b) - set(cols_a)))
    print("income-like columns in the first:", [c for c in cols_a if any(k in c for k in ("income", "gains", "social_security", "pension", "ira"))])
    s = b[b.person_support_clone_index == 0].set_index(["hs", "person_source_id"])
    assert s.index.is_unique
    shared = [c for c in extra if c in cols_a and c in cols_b]
    for clone, g in a.groupby("person_support_clone_index"):
        t = s[shared].reindex(pd.MultiIndex.from_frame(g[["hs", "person_source_id"]]))
        found = t[shared[0]].notna().to_numpy()
        print(f"clone {clone}: {len(g)} people, matched {found.mean():.4f}, by weight {np.average(found, weights=g.w):.4f}")
        for c in shared:
            x, y = g[c].to_numpy()[found], t[c].to_numpy()[found]
            same = np.isclose(x.astype(float), y.astype(float), rtol=1e-6) if pd.api.types.is_numeric_dtype(g[c]) or g[c].dtype == bool else x == y
            print(f"    same {c}: {np.mean(same):.4f}")
