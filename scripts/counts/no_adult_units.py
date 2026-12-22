"""How many poverty units (SPM units) in a US local-area file have no adult? Counts only, by state and by kind of quarters.

    python no_adult_units.py FILE.h5 OUT.csv
    python no_adult_units.py --selftest

Keep it beside census_dependents.py: it uses that script's table reader. Needs h5py, numpy and pandas. A unit has an adult
if anyone in it is 18 or over, or is 15 to 17 and marked is_spm_independent_minor_role. The Census codes TYPEHUGQ as 1 for a
housing unit, 2 for institutional and 3 for other group quarters. Records without the code came from another survey and are
"not Census". Each row gives units, units without an adult (records and weighted), and the people in them.
"""
import sys
import h5py, numpy as np, pandas as pd
from census_dependents import Table, number

KINDS = {1: "housing unit", 2: "institutional group quarters", 3: "other group quarters", 0: "not Census"}


def count(path):
    with h5py.File(path, "r") as f:
        H, T = Table(f, "household"), Table(f, "person")
        need = [c for c in ("household_id", "household_weight", "state_fips", "TYPEHUGQ") if c not in H] + [c for c in ("person_household_id", "person_spm_unit_id", "age", "is_spm_independent_minor_role") if c not in T]
        if need: raise SystemExit(f"columns missing from this file: {need}")
        h = pd.concat([pd.DataFrame({"id": x["household_id"].astype(np.int64), "w": number(x["household_weight"]), "state": number(x["state_fips"]).astype(np.int16), "kind": np.nan_to_num(number(x["TYPEHUGQ"])).astype(np.int8)})
                       for _, x in H.read(["household_id", "household_weight", "state_fips", "TYPEHUGQ"])], ignore_index=True)
        parts = []
        for _, p in T.read(["person_household_id", "person_spm_unit_id", "age", "is_spm_independent_minor_role"]):
            age = number(p["age"]); role = p["is_spm_independent_minor_role"]; role = role.astype(bool) if role.dtype.kind in "biuf" else np.isin(role, ["True", "1"])
            if np.isnan(age).any(): raise SystemExit("a person has no age")
            parts.append(pd.DataFrame({"unit": p["person_spm_unit_id"].astype(np.int64), "id": p["person_household_id"].astype(np.int64), "adult": (age >= 18) | ((age >= 15) & role)}))
    if not h.id.is_unique: raise SystemExit("a household is listed twice")
    u = pd.concat(parts, ignore_index=True).groupby("unit").agg(id=("id", "first"), homes=("id", "nunique"), adult=("adult", "any"), people=("adult", "size")).reset_index()
    if (u.homes > 1).any(): raise SystemExit("a unit spans two households")
    u = u.merge(h, on="id", how="left", validate="many_to_one")
    if u.w.isna().any(): raise SystemExit("a unit's household is not in the household table")
    if not set(u.kind) <= set(KINDS): raise SystemExit(f"unknown TYPEHUGQ codes: {sorted(set(u.kind) - set(KINDS))}")
    bad = ~u.adult; u["weighted_units"] = u.w; u["no_adult_units"] = bad.astype(int); u["no_adult_weighted"] = u.w * bad; u["people_in_them"] = u.people * bad; u["quarters"] = u.kind.map(KINDS)
    cols = ["weighted_units", "no_adult_units", "no_adult_weighted", "people_in_them"]
    out = u.groupby(["state", "quarters"])[cols].sum(); out.insert(0, "units", u.groupby(["state", "quarters"]).size())
    return out.reset_index()


def selftest():
    import tempfile
    h = np.array([(1, 10.0, 48, 1.0), (2, 20.0, 48, 3.0), (3, 30.0, 48, np.nan), (4, 40.0, 6, 2.0)], [("household_id", "i8"), ("household_weight", "f8"), ("state_fips", "i8"), ("TYPEHUGQ", "f8")])
    p = np.array([(1, 11, 40, 0), (1, 11, 9, 0), (1, 12, 16, 0), (1, 12, 3, 0), (1, 13, 16, 1), (2, 21, 17, 0), (3, 31, 14, 1), (4, 41, 18, 0)], [("person_household_id", "i8"), ("person_spm_unit_id", "i8"), ("age", "f8"), ("is_spm_independent_minor_role", "u1")])
    with tempfile.TemporaryDirectory() as t:
        with h5py.File(f"{t}/x.h5", "w") as f: f["household/table"] = h; f["person/table"] = p
        r = count(f"{t}/x.h5").set_index(["state", "quarters"])
    # Home 1 has three units: an adult, a 16-year-old without the mark plus a child, and a 16-year-old with it. A mark at 14 doesn't count.
    want = {(48, "housing unit"): (3, 30, 1, 10, 2), (48, "other group quarters"): (1, 20, 1, 20, 1), (48, "not Census"): (1, 30, 1, 30, 1), (6, "institutional group quarters"): (1, 40, 0, 0, 0)}
    assert {k: tuple(float(x) for x in r.loc[k]) for k in r.index} == want, r
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]: selftest(); sys.exit()
    if len(sys.argv) != 3: raise SystemExit(__doc__)
    r = count(sys.argv[1]); r.to_csv(sys.argv[2], index=False); pd.set_option("display.width", 200); pd.set_option("display.max_rows", 1000)
    print(r.groupby("quarters")[["units", "weighted_units", "no_adult_units", "no_adult_weighted", "people_in_them"]].sum().round(0).to_string()); print(r.round(0).to_string(index=False))
