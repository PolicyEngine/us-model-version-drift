"""Do copied records still carry the person's own raw survey answers? (microcosm#2105)

    python -B raw_check.py BUILD.h5 FULLER.h5
    python -B raw_check.py --selftest

Finds each copied person's survey record in the fuller build by survey year, Census household and Census person id (same age and
sex), and compares the raw answers. Totals only.
"""
import sys
import numpy as np, pandas as pd

RAW = ["WSAL_VAL", "SEMP_VAL", "INT_VAL", "DIV_VAL", "CAP_VAL", "PNSN_VAL", "ANN_VAL", "DST_VAL1", "DST_VAL2", "DST_VAL1_YNG", "DST_VAL2_YNG", "RNT_VAL", "FRSE_VAL", "OI_VAL"]
ID = ["source_year", "source_household_id", "source_person_id"]
KEYS = ["person_support_clone_index", "tax_unit_role_input", "age", "is_female", *ID]


def text(x): return x.map(lambda v: v.decode() if isinstance(v, bytes) else str(v))


def load(path):
    with pd.HDFStore(path, "r") as s:
        have = list(s.select("person", start=0, stop=1).columns); p = s.select("person", columns=[*KEYS, *[c for c in RAW if c in have]])
    p["source_person_id"] = text(p.source_person_id); return p


def check(p, q):
    raw = [c for c in RAW if c in p and c in q]; print("not in both files:", [c for c in RAW if c not in raw])
    s = q[q.person_support_clone_index == 0].set_index(ID); assert s.index.is_unique
    c = p[p.person_support_clone_index > 0].reset_index(drop=True); t = s.reindex(pd.MultiIndex.from_frame(c[ID])).reset_index(drop=True)
    same = ((t.age == c.age) & (t.is_female == c.is_female)).to_numpy(); dep = text(c.tax_unit_role_input).str.upper().eq("DEPENDENT").to_numpy()
    x, y = (z[raw].apply(pd.to_numeric).to_numpy(float) for z in (c, t)); equal = x == y; some = same[:, None] & ((x != 0) | (y != 0))
    out = pd.DataFrame(dict(answers_not_zero=some.sum(0), share_equal=[equal[some[:, j], j].mean() if some[:, j].any() else np.nan for j in range(len(raw))],
                            dependents_not_zero=(some & dep[:, None]).sum(0), dependents_different=(some & dep[:, None] & ~equal).sum(0)), index=raw)
    print(f"copied people {len(c)}, found {same.mean():.4f}; every answer equal for {equal[same].all(1).mean():.6f} of those found")
    blank = x[~same]; print(f"not found: {len(blank)}; with some raw answer above or below zero {float((blank != 0).any(1).mean()) if len(blank) else 0:.4f}; found: {float((x[same] != 0).any(1).mean()):.4f}")
    print(out.round(6).to_string()); return out


def selftest():
    p = pd.DataFrame(dict(person_support_clone_index=[0, 1, 1], tax_unit_role_input=[b"HEAD", b"HEAD", b"DEPENDENT"], age=[40, 40, 9], is_female=[1, 1, 0], source_year=2024, source_household_id=1, source_person_id=["a", "a", "b"], WSAL_VAL=[5, 5, 7], SEMP_VAL=[1, 2, 0]))
    q = pd.DataFrame(dict(person_support_clone_index=[0, 0], tax_unit_role_input=[b"HEAD", b"DEPENDENT"], age=[40, 9], is_female=[1, 0], source_year=2024, source_household_id=1, source_person_id=["a", "b"], WSAL_VAL=[5, 8], SEMP_VAL=[1, 0]))
    o = check(p, q); assert o.share_equal.tolist() == [.5, 0] and o.dependents_different.tolist() == [1, 0]; print("selftest ok")


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["--selftest"] else check(load(sys.argv[1]), load(sys.argv[2]))
