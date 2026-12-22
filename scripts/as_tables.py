"""Copy the columns where.py reads out of a file stored in pandas' fixed layout, into the table layout it expects.

    python -B as_tables.py BUILD.h5 SMALL.h5      or      python -B as_tables.py --selftest

Values are copied as they are, row for row; text becomes bytes. Needs h5py, numpy, pandas and tables.
"""
import sys, tempfile, os
import h5py, numpy as np, tables

PERSON = ("person_household_id", "person_support_clone_index", "tax_unit_role_input", "age", "taxable_sep_distributions",
          "taxable_ira_distributions", "taxable_401k_distributions", "taxable_403b_distributions", "keogh_distributions")
HOUSEHOLD = ("household_id", "household_weight", "state_fips")


def convert(path, out, step=100_000):
    with h5py.File(path, "r") as f, tables.open_file(path, "r") as t, h5py.File(out, "w") as g:
        for name, wanted in (("person", PERSON), ("household", HOUSEHOLD)):
            group = f[name]; n = group["axis1"].shape[0]; have = [c.decode() for c in group["axis0"][:]]
            keep = [c for c in have if c in wanted or "spine" in c.lower()]; missing = [c for c in wanted if c not in have]; cols = {}
            for i in range(int(group.attrs["nblocks"])):
                items = [c.decode() for c in group[f"block{i}_items"][:]]; pick = [c for c in keep if c in items]
                if not pick: continue
                node = group[f"block{i}_values"]; assert group.attrs["ndim"] == 2
                if node.dtype == object:
                    whole = np.asarray(t.get_node(f"/{name}/block{i}_values")[0], dtype=object)
                    whole = whole[:, None] if whole.ndim == 1 else whole if whole.shape[0] == n else whole.T
                    assert whole.shape == (n, len(items)), (whole.shape, n, len(items))
                    for c in pick: cols[c] = np.array(["" if v is None else str(v) for v in whole[:, items.index(c)]]).astype("S")
                else:
                    assert node.shape == (n, len(items)), (node.shape, n, len(items)); where = [items.index(c) for c in pick]; parts = [node[a:min(a + step, n)][:, where] for a in range(0, n, step)]
                    whole = np.concatenate(parts)
                    for j, c in enumerate(pick): cols[c] = whole[:, j]
            assert set(cols) == set(keep), set(keep) ^ set(cols)
            row = np.empty(n, dtype=[(c, cols[c].dtype) for c in keep])
            for c in keep: row[c] = cols[c]
            g.create_group(name).create_dataset("table", data=row); print(name, n, "rows; copied", keep, "; not in the file", missing, flush=True)


def selftest():
    import pandas as pd
    r = np.random.default_rng(0); n = 1_000
    p = pd.DataFrame({"person_id": np.arange(n), "person_household_id": r.integers(0, 50, n), "person_support_clone_index": r.integers(0, 2, n), "tax_unit_role_input": r.choice(["HEAD", "SPOUSE", "DEPENDENT"], n).astype(object),
                      "age": r.integers(0, 90, n).astype(float), "taxable_sep_distributions": r.random(n) * 1e5, "other": r.random(n), "taxable_ira_distributions": r.random(n).astype(np.float32), "flag": r.random(n) > 0.5, "person_spine": r.choice(["asec", "acs"], n).astype(object)})
    h = pd.DataFrame({"household_id": np.arange(50), "household_weight": r.random(50) * 1e3, "state_fips": r.integers(1, 56, 50), "name": ["x"] * 50})
    with tempfile.TemporaryDirectory() as d:
        a, b = os.path.join(d, "a.h5"), os.path.join(d, "b.h5"); p.to_hdf(a, key="person", format="fixed"); h.to_hdf(a, key="household", format="fixed"); convert(a, b, step=300)
        with h5py.File(b, "r") as g:
            for name, frame in (("person", p), ("household", h)):
                t = g[name]["table"][:]; assert "other" not in t.dtype.names and len(t) == len(frame)
                for c in t.dtype.names: want = frame[c].to_numpy(); got = t[c]; assert (got.astype(str) == want.astype(str)).all() if got.dtype.kind == "S" else np.array_equal(got, want), c
            assert {"person_spine", "tax_unit_role_input", "age"} <= set(g["person"]["table"].dtype.names)
    print("self-test passed")


if __name__ == "__main__": selftest() if sys.argv[1] == "--selftest" else convert(sys.argv[1], sys.argv[2])
