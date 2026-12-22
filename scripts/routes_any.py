"""routes_both.py on any public build, by URL, a slice at a time, CPS records only.

    python -B routes_any.py BUILD.h5|URL OUT.csv
    python -B routes_any.py --selftest

A local-area file holds Census records too. They have no survey copy, so this leaves them out (household_spine starting "acs").
Reads pandas' table and fixed layouts through dependents_held.slices.
"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dependents_held as d
import routes_both as rb


class Sliced:
    """The two HDFStore calls routes_both.load makes, without the Census records."""
    def __init__(self, path, mode="r"):
        import h5py
        self.f = h5py.File(d.Remote(path) if path.startswith("https://") else path, "r")
        keys = ["household_id", "household_source_id", "household_weight"] + (["household_spine"] if "household_spine" in d.names(self.f, "household") else [])
        self.h = pd.concat(d.slices(self.f, "household", keys), ignore_index=True)
        if "household_spine" in self.h: acs = d.text(self.h.household_spine).str.startswith("acs").to_numpy(); print("Census households left out:", int(acs.sum()), "of", len(acs)); self.h = self.h[~acs]
        self.ids = pd.Index(self.h.household_id)
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def select(self, table, columns=None, start=None, stop=None):
        if table == "household": return self.h[columns].reset_index(drop=True)
        if columns is None: return pd.DataFrame(columns=d.names(self.f, "person"))
        return pd.concat([p[p.person_household_id.isin(self.ids)] for p in d.slices(self.f, "person", list(columns))], ignore_index=True)[list(columns)]


def run(path):
    kept, pd.HDFStore = pd.HDFStore, Sliced
    try: q, columns = rb.load(path)
    finally: pd.HDFStore = kept
    return rb.table(q, columns)


def selftest():
    import tempfile
    w, s, b = "employment_income_before_lsr", "s_corp_income", "self_employment_income_before_lsr"
    h = pd.DataFrame(dict(household_id=[1, 2, 3], household_weight=[1e6, 2e6, 5e6], household_source_id=[7, 7, 7], household_spine=["asec_puf", "asec_puf", "acs_2024_1yr"]))
    p = pd.DataFrame(dict(person_household_id=[1, 1, 2, 2, 3, 3], person_tax_unit_id=[1, 1, 2, 2, 3, 3], person_source_id=[1, 2, 1, 2, 1, 2], person_support_clone_index=[0, 0, 1, 1, 0, 0], tax_unit_role_input=["HEAD", "DEPENDENT"] * 3))
    for c in [w, b, "sstb_" + b, s]: p[c] = 0.0
    p.loc[[0, 1, 3], w] = [5e4, 3e3, 9e4]; p.loc[3, s] = -2e3; p.loc[1, b] = 5.0; p.loc[3, "sstb_" + b] = 80.0; p.loc[5, s] = 6e4
    for layout in ("table", "fixed"):
        with tempfile.TemporaryDirectory() as t:
            with pd.HDFStore(t + "/x.h5", "w") as f:
                for k, v in (("household", h), ("person", p)): f.put(k, v, format=layout, data_columns=True if layout == "table" else None)
            o = run(t + "/x.h5").query("who == 'all dependents'").set_index("column")
        assert o.route.to_dict() == {w: "shared", b: "only holder", s: "first row"}, o
        assert np.isclose(o.positive_b[w], 180) and np.isclose(o.same_people_in_survey_b[w], 6) and np.isclose(o.negative_b[s], -4) and np.isclose(o.positive_b[b], 0.16)
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]: selftest(); sys.exit()
    t = run(sys.argv[1]); pd.set_option("display.width", 220); pd.set_option("display.max_rows", 500)
    print("\nAll columns together, by route ($B)"); print(t.groupby(["clone", "who", "route"])[["records", "positive_b", "negative_b", "same_people_in_survey_b"]].sum().round(2).to_string())
    print("\nBy column"); print(t.round(3).to_string(index=False)); t.to_csv(sys.argv[2], index=False); sys.stdout.flush(); os._exit(0)
