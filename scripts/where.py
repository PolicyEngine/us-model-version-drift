"""Whose records hold the SEP withdrawals in a US build (microcosm#2134)? A count, no model run.

    python -B where.py BUILD.h5 OUT_PREFIX        needs h5py, numpy and pandas; reads 100,000 rows at a time

Works on national and local builds. Dollars are the file's own 2024 dollars at its own household weights. A missing value counts as nothing held, and
is reported; a record with no weight isn't counted as a holder. Half: copied is person_support_clone_index above 0. Local files also say which survey a row came from.
Check it before use: spm-20260915 must give 321.873 in all (0.58 survey, 321.30 copied), and 3b3de63-5f8ee819d241 must give 2.579.
"""
import hashlib, json, os, sys
import h5py, numpy as np, pandas as pd

COLUMN = "taxable_sep_distributions"
OTHERS = ("taxable_ira_distributions", "taxable_401k_distributions", "taxable_403b_distributions", "keogh_distributions")


def table(f, name, columns, step=100_000):
    t = f[name]["table"]; n = t.shape[0]; have = t.dtype.names; keep = [c for c in columns if c in have]; out = {c: [] for c in keep}
    for a in range(0, n, step):
        x = t[a:min(a + step, n)]
        for c in keep: out[c].append(x[c].copy())
    return pd.DataFrame({c: np.concatenate(v) for c, v in out.items()}), have


def main(path, out):
    sha = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 24), b""): sha.update(b)
    with h5py.File(path, "r") as f:
        p, names = table(f, "person", ["person_household_id", "person_support_clone_index", "tax_unit_role_input", "age", COLUMN, *OTHERS] + [c for c in f["person"]["table"].dtype.names if "spine" in c.lower()])
        h, hnames = table(f, "household", ["household_id", "household_weight", "state_fips"] + [c for c in f["household"]["table"].dtype.names if "spine" in c.lower()])
    for c in [c for c in hnames if "spine" in c.lower() and c not in p]: p[c] = h.set_index("household_id")[c].reindex(p.person_household_id).to_numpy()
    spine = [c for c in p if "spine" in c.lower()]; print("rows", len(p), "| spine columns:", spine, flush=True)
    for c in ("person_household_id", "person_support_clone_index", COLUMN): assert c in p, f"the file has no {c}"
    h = h.set_index("household_id"); assert h.index.is_unique and p.person_household_id.isin(h.index).all(), "a person without a household"
    w = h.household_weight.reindex(p.person_household_id).to_numpy(float); state = h.state_fips.reindex(p.person_household_id).to_numpy(); assert np.isfinite(w).all()
    word = lambda s: s.map(lambda v: v.decode() if isinstance(v, bytes) else str(v)).str.strip()
    amount = pd.to_numeric(p[COLUMN], errors="coerce"); missing = amount.isna().to_numpy(); x = amount.fillna(0).to_numpy(float); bn = x * w / 1e9; copied = pd.to_numeric(p.person_support_clone_index, errors="coerce").fillna(0).to_numpy() > 0; age = pd.to_numeric(p.age, errors="coerce").to_numpy(float); rows = []
    def row(kind, name, m):
        k = m & (x != 0) & (w > 0); big = np.sort(bn[k])[::-1]; tot = big.sum()
        rows.append(dict(kind=kind, name=name, sep_bn=round(float(tot), 4), records=int(k.sum()), holders_m=round(float(w[k].sum() / 1e6), 4), mean_held=round(float(1e9 * tot / w[k].sum())) if k.any() else 0, largest_held=round(float(x[k].max())) if k.any() else 0,
                         people_m=round(float(w[m].sum() / 1e6), 3), missing_rows=int((m & missing).sum()), largest_record_pct=round(100 * float(big[:1].sum() / tot), 2) if tot else None, ten_largest_pct=round(100 * float(big[:10].sum() / tot), 2) if tot else None, hundred_largest_pct=round(100 * float(big[:100].sum() / tot), 2) if tot else None,
                         **{c.replace("_distributions", "_bn"): round(float((pd.to_numeric(p[c], errors="coerce").fillna(0).to_numpy(float) * w)[m].sum() / 1e9), 4) for c in OTHERS if c in p}))
    every = np.ones(len(p), bool); row("all", "everybody", every); row("half", "survey or census", ~copied); row("half", "copied", copied)
    for c in spine:
        s = word(p[c])
        if s.nunique() <= 12:
            for v in sorted(s.unique()): row(c, v, (s == v).to_numpy())
    if "tax_unit_role_input" in p:
        r = word(p.tax_unit_role_input).str.upper()
        for v in sorted(r.unique())[:8]: row("role on copies", v, copied & (r == v).to_numpy())
    for a, b in ((0, 25), (25, 45), (45, 60), (60, 65), (65, 75), (75, 200)): row("age", f"{a} to {b - 1}" if b < 200 else f"{a} and over", (age >= a) & (age < b))
    for a, b in ((0, 1e4), (1e4, 1e5), (1e5, 1e6), (1e6, 1e12)): row("amount held", f"above {a:,.0f}, up to {b:,.0f}", (x > a) & (x <= b))
    for s in sorted(pd.unique(state)): row("state_fips", int(s), state == s)
    t = pd.DataFrame(rows); assert abs(t[t.kind == "half"].sep_bn.sum() - t.sep_bn[0]) < 1e-3 and abs(t[t.kind == "state_fips"].sep_bn.sum() - t.sep_bn[0]) < 1e-2, "the parts don't add up"
    t.to_csv(out + "-where.csv", index=False); print(t.to_string(index=False))
    json.dump(dict(dataset=os.path.basename(os.path.dirname(os.path.abspath(path))), dataset_sha256=sha.hexdigest(), column=COLUMN, dollars="the file's own 2024 dollars and weights", script_sha256=hashlib.sha256(open(__file__, "rb").read()).hexdigest()), open(out + "-where.json", "w"), indent=1)


if __name__ == "__main__": main(sys.argv[1], sys.argv[2])
