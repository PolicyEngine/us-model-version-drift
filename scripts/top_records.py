"""Which dependents carry the most weighted income in a build, and how much of it is one record's weight? (microcosm#2105)

    python -B top_records.py BUILD.h5
    python -B top_records.py --selftest

The builds are public files of synthetic and survey-based records. Prints totals and the ten largest rows, no ids.
"""
import sys
import numpy as np, pandas as pd

COLUMNS = """employment_income_before_lsr self_employment_income_before_lsr sstb_self_employment_income_before_lsr taxable_interest_income qualified_dividend_income non_qualified_dividend_income
long_term_capital_gains_before_response short_term_capital_gains long_term_capital_gains_on_collectibles non_sch_d_capital_gains taxable_private_pension_income taxable_public_pension_income taxable_ira_distributions
taxable_401k_distributions taxable_403b_distributions keogh_distributions taxable_sep_distributions rental_income estate_income farm_income farm_operations_income farm_rent_income miscellaneous_income partnership_income
s_corp_income alimony_income salt_refund_income""".split()


def text(s): return s.map(lambda v: v.decode() if isinstance(v, bytes) else str(v)).str.upper()


def load(path):
    with pd.HDFStore(path, "r") as s:
        have = list(s.select("person", start=0, stop=1).columns); cols = [c for c in COLUMNS if c in have]; n = s.get_storer("person").nrows
        p = pd.concat([s.select("person", columns=["person_household_id", "person_tax_unit_id", "person_support_clone_index", "tax_unit_role_input", "age", *cols], start=a, stop=a + 60_000) for a in range(0, n, 60_000)], ignore_index=True)
        h = s.select("household", columns=["household_id", "household_weight"]).set_index("household_id").household_weight
    p["w"] = p.person_household_id.map(h).astype(float); return p, cols, h


def report(p, cols, h):
    x = p[cols].apply(pd.to_numeric).fillna(0).to_numpy(float); p = p.assign(total=x.sum(1), role=text(p.tax_unit_role_input)); w = p.w.to_numpy(); q = h[h > 0]
    print("household weights: records", len(h), "median", round(q.median()), "99th percentile", round(q.quantile(.99)), "99.9th", round(q.quantile(.999)), "largest", round(h.max()))
    print("columns with all kinds: everyone's income, one record's largest weighted amount, and that record's role and copy half ($bn)")
    for j, c in enumerate(cols):
        a = x[:, j] * w / 1e9; k = int(np.abs(a).argmax())
        if abs(a[k]) > .05 * max(abs(a.sum()), 1) or abs(a[k]) > 5: print(f"  {c}: everyone {a.sum():.1f}, largest record {a[k]:.1f} ({p.role[k]}, clone {p.person_support_clone_index[k]}, amount {x[k, j]:,.0f}, weight {w[k]:,.0f})")
    d = p[p.role.eq("DEPENDENT") & (p.person_support_clone_index > 0)].copy(); d["b"] = d.total * d.w / 1e9; d = d.sort_values("b", ascending=False); size = p.groupby("person_tax_unit_id").size()
    print(f"copied dependents: {len(d)} records hold {d.b.sum():.2f}bn; largest 1 {d.b[:1].sum():.2f}, 5 {d.b[:5].sum():.2f}, 10 {d.b[:10].sum():.2f}, 50 {d.b[:50].sum():.2f}")
    for i, r in d.head(10).iterrows():
        parts = sorted(((cols[j], x[i, j]) for j in range(len(cols)) if abs(x[i, j]) > 1000), key=lambda t: -abs(t[1]))[:4]
        print(f"  {r.b:7.2f}bn  weight {r.w:>10,.0f} (rank {int((h > r.w).sum()) + 1} of {len(h)})  age {r.age:.0f}  unit of {size[r.person_tax_unit_id]}  " + ", ".join(f"{c} {v:,.0f}" for c, v in parts))


def selftest():
    p = pd.DataFrame(dict(person_household_id=[1, 1, 2], person_tax_unit_id=[1, 1, 2], person_support_clone_index=[1, 1, 1], tax_unit_role_input=[b"HEAD", b"DEPENDENT", b"HEAD"], age=[40, 9, 50], w=[1e6, 1e6, 2.0], s_corp_income=[0, 5e3, 1.0]))
    report(p, ["s_corp_income"], pd.Series([1e6, 2.0], index=[1, 2])); print("selftest ok")


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["--selftest"] else report(*load(sys.argv[1]))
