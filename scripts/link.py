"""Can Census source ids find the survey record behind each copied person of one build in a fuller build (microcosm#2105)?

    python -B link.py BUILD.h5 FULLER.h5 OUT.json     totals only, no simulation; needs routes.py beside it
    python -B link.py --selftest

A small national file keeps few of the survey records its copies came from, so what a copied dependent reported can't be read
from the same file. This looks the person up in a fuller build by survey year, Census household and Census person id, checks
age and sex, and compares the listed income (not Social Security). Amounts were aged by two different builds, so the check on
people found in both builds' survey halves comes first: read it before the excess.
"""
import json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from routes import FLOORED, SIGNED

ID = ["source_year", "source_household_id", "source_person_id"]
KEYS = ["person_household_id", "person_tax_unit_id", "person_support_clone_index", "tax_unit_role_input", "age", "is_female", *ID]


def load(path):
    with pd.HDFStore(path, "r") as s:
        have = list(s.select("person", start=0, stop=1).columns); cols = [c for c in FLOORED + SIGNED if c in have and not c.startswith("social_security_")]
        n = s.get_storer("person").nrows; p = pd.concat([s.select("person", columns=KEYS + cols, start=a, stop=a + 50_000) for a in range(0, n, 50_000)], ignore_index=True)
        h = s.select("household", columns=["household_id", "household_weight"]).set_index("household_id")
    p["w"] = h.household_weight.reindex(p.person_household_id).to_numpy(float); p[cols] = p[cols].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    p["dep"] = p.tax_unit_role_input.astype(str).str.upper().str.contains("DEPENDENT"); return p, cols


def compare(p, cols, full, fcols):
    both = [c for c in cols if c in fcols]; out = dict(columns_only_in_one=sorted(set(cols) ^ set(fcols)))
    survey = full[full.person_support_clone_index == 0]; out["fuller_survey_people"] = len(survey); out["fuller_repeated_ids"] = int(survey.duplicated(ID).sum())
    out["fuller_years"] = {int(k): int(v) for k, v in survey.source_year.value_counts().sort_index().items()}
    s = survey.drop_duplicates(ID, keep=False).set_index(ID); s = s[[*both, "age", "is_female"]].add_prefix("s_")
    j = p.join(s, on=ID); j["found"] = j.s_age.notna(); j["same"] = j.found & (j.age - j.s_age).abs().le(1) & (j.is_female == j.s_is_female)
    for name, t in (("survey_half", j[j.person_support_clone_index == 0]), ("copies", j[j.person_support_clone_index > 0])):
        o = out[name] = dict(people=len(t), found=round(float(t.found.mean()), 4), same_age_and_sex_of_found=round(float(t.same.sum() / max(t.found.sum(), 1)), 4))
        o["by_year"] = {int(y): [len(g), round(float(g.found.mean()), 4), round(float(g.same.sum() / max(g.found.sum(), 1)), 4)] for y, g in t.groupby("source_year")}
        whole = t.groupby("person_tax_unit_id").same.transform("all"); o["people_in_units_found_whole"] = round(float(whole.mean()), 4); o["share_by_weight"] = round(float(t.w[whole].sum() / t.w.sum()), 4)
        total = lambda m, pre="": round(float((t.loc[m, [pre + c for c in both]].sum(axis=1) * t.w[m]).sum() / 1e9), 3)
        d = t.dep; o["dependents_hold_b"] = total(d); o["in_units_found_whole"] = dict(dependents_hold_b=total(d & whole), same_people_reported_b=total(d & whole, "s_"), everyone_holds_b=total(whole), everyone_reported_b=total(whole, "s_"))
        high = d & (t[both].sum(axis=1) > 1e5); o["dependents_over_100k"] = dict(records=int(high.sum()), hold_b=total(high), records_found=int((high & whole).sum()), found_hold_b=total(high & whole), found_reported_b=total(high & whole, "s_"))
        w = t[t.same & (t.employment_income_before_lsr > 0) & (t.s_employment_income_before_lsr > 0)]; r = w.employment_income_before_lsr / w.s_employment_income_before_lsr
        o["wage_ratio_quartiles_by_year"] = {int(y): [round(float(x), 4) for x in g.quantile([.25, .5, .75])] for y, g in r.groupby(w.source_year)}
    return out


def selftest():
    f = pd.DataFrame(dict(person_household_id=[1, 1, 2], person_tax_unit_id=[1, 1, 2], person_support_clone_index=0, tax_unit_role_input=["HEAD", "DEPENDENT", "HEAD"], age=[40.0, 16, 50], is_female=[1, 0, 1],
                          source_year=2024, source_household_id=[7, 7, 8], source_person_id=["a", "b", "c"], employment_income_before_lsr=[5e4, 3e3, 1e4], w=1e6)); f["dep"] = f.tax_unit_role_input.eq("DEPENDENT")
    p = f.iloc[:2].assign(person_support_clone_index=1, employment_income_before_lsr=[0.0, 1.2e5]); q = f.iloc[2:].assign(person_support_clone_index=1, source_year=2022)
    o = compare(pd.concat([p, q], ignore_index=True), ["employment_income_before_lsr"], f, ["employment_income_before_lsr"])["copies"]
    assert o["people"] == 3 and np.isclose(o["found"], .6667) and o["in_units_found_whole"]["dependents_hold_b"] == 120 and o["in_units_found_whole"]["same_people_reported_b"] == 3 and o["dependents_over_100k"]["records_found"] == 1, o
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]: selftest(); sys.exit()
    o = compare(*load(sys.argv[1]), *load(sys.argv[2])); json.dump(o, open(sys.argv[3], "w"), indent=1); print(json.dumps(o, indent=1))
