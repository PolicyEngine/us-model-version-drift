"""Every person column in a build: what dependents on copied records hold, and what the same people hold in the survey (microcosm#2105).

    python -B scan.py BUILD.h5 FULLER.h5 OUT.csv     totals only, no simulation
    python -B scan.py --selftest

Survey records are found in the fuller build by survey year, Census household and Census person id, with the same age and
sex. Only copied units found whole count. Amounts are weighted, in $bn; a true/false column is weighted people, in millions.
"""
import os, sys
import numpy as np, pandas as pd

ID = ["source_year", "source_household_id", "source_person_id"]
KEYS = ["person_household_id", "person_tax_unit_id", "person_support_clone_index", "tax_unit_role_input", "age", "is_female", *ID]


def text(x): return x.map(lambda v: v.decode() if isinstance(v, bytes) else str(v))


def load(path, survey_only=False):
    with pd.HDFStore(path, "r") as s:
        head = s.select("person", start=0, stop=1); first = list(head.columns).index("person_tax_unit_id")  # raw Census columns come before the model's
        cols = [c for c in head.columns[first:] if c not in KEYS and not c.endswith("_id") and "person_support" not in c and head[c].dtype.kind in "fub"]
        n = s.get_storer("person").nrows; parts = []
        for a in range(0, n, 40_000):
            x = s.select("person", start=a, stop=a + 40_000)
            if survey_only: x = x[x.person_support_clone_index == 0]
            k = x[KEYS].copy(); k["source_person_id"] = text(k.source_person_id); k["tax_unit_role_input"] = text(k.tax_unit_role_input).str.upper(); parts.append(pd.concat([k, x[cols].astype("float32")], axis=1))
        h = s.select("household", columns=["household_id", "household_weight"]).set_index("household_id").household_weight; flags = {c for c in cols if head[c].dtype.kind in "ub"}
    p = pd.concat(parts, ignore_index=True); p["w"] = p.person_household_id.map(h).astype(float); return p, cols, flags


def scan(p, cols, flags, full, fcols):
    both = [c for c in cols if c in set(fcols)]; print("columns in only one file:", sorted(set(cols) ^ set(fcols)))
    s = full.set_index(ID); assert s.index.is_unique
    c = p[p.person_support_clone_index > 0].reset_index(drop=True); t = s.reindex(pd.MultiIndex.from_frame(c[ID])).reset_index(drop=True)
    same = (t.age == c.age) & (t.is_female == c.is_female); whole = same.groupby(c.person_tax_unit_id).transform("all").to_numpy()
    print(f"copied people {len(c)}, in units found whole {whole.mean():.4f}, by weight {c.w[whole].sum() / c.w.sum():.4f}")
    c, t = c[whole].reset_index(drop=True), t[whole].reset_index(drop=True); dep, w = c.tax_unit_role_input.eq("DEPENDENT").to_numpy(), c.w.to_numpy(); rows = []
    for k in both:
        scale = 1e6 if k in flags else 1e9; x, y = (np.nan_to_num(z[k].to_numpy(float)) * w / scale for z in (c, t)); d = np.sort(np.abs(x[dep]))[::-1]
        rows.append(dict(column=k, unit="m people" if k in flags else "$bn", everyone_holds=x.sum(), everyone_survey=y.sum(), dependents_hold=x[dep].sum(), same_people_survey=y[dep].sum(),
                         records_holding=int((x[dep] != 0).sum()), ten_largest_share=d[:10].sum() / d.sum() if d.sum() else 0.0, moved_in=np.clip(x - y, 0, None)[dep].sum()))
    o = pd.DataFrame(rows); o["difference"] = o.dependents_hold - o.same_people_survey; return o.sort_values("moved_in", ascending=False)


def selftest():
    import tempfile
    p = pd.DataFrame(dict(A_AGE=[1, 2, 3, 4], person_tax_unit_id=[1, 1, 2, 2], person_household_id=[1, 1, 2, 2], person_support_clone_index=[0, 0, 1, 1], tax_unit_role_input=["HEAD", "DEPENDENT"] * 2, age=[40.0, 17, 40, 17], is_female=np.array([1, 0, 1, 0], "u1"),
                          source_year=2024, source_household_id=7, source_person_id=["a", "b", "a", "b"], wage=[5.0, 1e3, 0, 5e3], flag=np.array([1, 0, 1, 1], "u1")))
    h = pd.DataFrame(dict(household_id=[1, 2], household_weight=[1e6, 2e6]))
    with tempfile.TemporaryDirectory() as d:
        with pd.HDFStore(d + "/x.h5", "w") as s: s.put("person", p, format="table", data_columns=True); s.put("household", h, format="table", data_columns=True)
        q, cols, flags = load(d + "/x.h5"); full, fcols, _ = load(d + "/x.h5", True)
    assert cols == ["wage", "flag"] and flags == {"flag"}, (cols, flags); o = scan(q, cols, flags, full, fcols).set_index("column")
    assert np.isclose(o.dependents_hold.wage, 10) and np.isclose(o.same_people_survey.wage, 2) and np.isclose(o.moved_in.wage, 8) and np.isclose(o.difference.flag, 2) and o.records_holding.wage == 1; print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]: selftest(); sys.exit()
    p, cols, flags = load(sys.argv[1]); full, fcols, _ = load(sys.argv[2], True); o = scan(p, cols, flags, full, fcols); o.round(5).to_csv(sys.argv[3], index=False)
    pd.set_option("display.width", 230); pd.set_option("display.max_rows", 500); print(o.round(3).to_string(index=False))
