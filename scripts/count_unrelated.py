"""Dependent children under 17 whom a data file marks as not related to the filer: how many, and who. Weighted totals only, no model.
    python -B count_unrelated.py BUILD.h5"""
import json, sys, numpy as np, pandas as pd
import trial
f = trial.File(sys.argv[1]); cols = f.columns("person"); print("layout", f.layout, "| sha256", trial.sha(sys.argv[1]))
print("columns about family links:", [c for c in cols if any(k in c.lower() for k in ("relat", "parent", "relship", "exprrp", "role", "clone", "source", "ph_seq", "partner"))])
want = [c for c in ("person_household_id", "person_tax_unit_id", "age", "is_related_to_head_or_spouse", "tax_unit_role_input", "RELSHIPP", "A_EXPRRP", "parent_1_id", "parent_2_id", "person_support_clone_index", "person_id") if c in cols]
p = f.read("person", want); h = f.read("household", ["household_id", "household_weight"]).set_index("household_id"); p["w"] = h.household_weight.reindex(p.person_household_id).to_numpy(float)
p["role"] = p.tax_unit_role_input.map(lambda v: v.decode() if isinstance(v, bytes) else str(v)).str.upper(); print("roles", p.role.value_counts().to_dict())
kid = (p.age < 17) & (p.role == "DEPENDENT"); out = kid & ~p.is_related_to_head_or_spouse.astype(bool)
def size(m): return f"{p.w[m].sum() / 1e6:.3f}m ({int(m.sum()):,} records)"
print("dependents under 17:", size(kid)); print("  marked unrelated:", size(out), f"= {100 * p.w[out].sum() / p.w[kid].sum():.2f}%"); print("  marked unrelated and under 6:", size(out & (p.age < 6)))
copy = p.person_support_clone_index.fillna(0).astype(int) > 0 if "person_support_clone_index" in p else pd.Series(False, index=p.index)
print("  first half of the file", size(out & ~copy), "| copies", size(out & copy))
names = {20: "reference person", 21: "spouse", 22: "unmarried partner", 23: "spouse", 24: "unmarried partner", 25: "own child", 26: "adopted child", 27: "stepchild", 28: "sibling", 29: "parent", 30: "grandchild", 31: "parent-in-law", 32: "child-in-law", 33: "other relative", 34: "roommate", 35: "foster child", 36: "other nonrelative"}
if "RELSHIPP" in p:
    acs = p.RELSHIPP.notna(); print("ACS people:", size(acs), "| ACS dependents under 17:", size(kid & acs), "| marked unrelated:", size(out & acs))
    partner = p.person_household_id.isin(p.person_household_id[p.RELSHIPP.isin([22, 24])]); adults = p.person_household_id.isin(p.person_household_id[p.RELSHIPP.isin([34, 36]) & (p.age >= 18)])
    for code, n in p.RELSHIPP[out & acs].value_counts().items():
        m = out & (p.RELSHIPP == code); print(f"  {names.get(int(code), code)}: {size(m)}; with the householder's unmarried partner in the home {size(m & partner)}; else with an unrelated adult {size(m & ~partner & adults)}")
    kept = kid & acs & ~out; print("  children marked related, by relationship:", {names.get(int(c), c): size(kept & (p.RELSHIPP == c)) for c in p.RELSHIPP[kept].value_counts().index})
if "A_EXPRRP" in p:
    cps = p.A_EXPRRP.notna() & (~p.RELSHIPP.notna() if "RELSHIPP" in p else True); print("CPS marked unrelated:", size(out & cps), {int(c): size(out & cps & (p.A_EXPRRP == c)) for c in p.A_EXPRRP[out & cps].value_counts().index})
if "parent_1_id" in p:
    linked = p.parent_1_id.fillna(0).ne(0) | p.parent_2_id.fillna(0).ne(0); print("  marked unrelated with a parent link:", size(out & linked), "| without:", size(out & ~linked))
heads = p[p.role.isin(["HEAD", "SPOUSE"])]
units = p.person_tax_unit_id.isin(p.person_tax_unit_id[out]); print("tax units with such a child:", f"{p.w[units & (p.role == 'HEAD')].sum() / 1e6:.3f}m")
