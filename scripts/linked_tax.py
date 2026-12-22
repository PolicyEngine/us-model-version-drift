"""Which results change when misplaced income moves off dependents, with survey amounts looked up by Census id? (PolicyEngine/microcosm#2105)

    python -B linked_tax.py BUILD.h5 DENSE.h5 OUT.json [reform ...]
    python -B linked_tax.py --selftest

A copied record gets its income totals from a tax-return draw, split over the tax unit by what each person reported in the
survey. A small national file keeps only some of the survey records its copies came from. The dense build keeps every survey
record of its three survey years, so this finds each copied person there by survey year, Census household and Census person
id, and checks age and sex. A copied unit changes only if all its members are found. Read the linked share first: where it is
below 1, every change is understated.
  as built       the file with the Marketplace price response turned off (aca_take_up_draw = -1), in every case, because the
                 model reads an income change as a price change
  first row      nobody in the unit reported this income, so the first person listed got it all: move it to the head
  only reporter  the dependent was the only one who reported it and got it all: keep the survey amount, move the rest
  survey cap     any other amount above what the dependent reported: keep the survey amount, move the rest
Each case includes the one before. The two self-employment columns are routed on their survey total, because the build moves a
person's whole total between them. Social Security stays where it is. Only households with a dependent who has income or is 15
or older are run, so differences between cases are national differences, but the levels of most totals are not national totals.
Weights are the build's own, not recalibrated. Totals only; no group under 30 records.
"""
import hashlib, json, os, sys, time
from datetime import datetime, timezone
from importlib.metadata import version

import numpy as np
import pandas as pd

SIGNED = ["short_term_capital_gains", "non_sch_d_capital_gains", "rental_income", "estate_income", "farm_income", "farm_operations_income",
          "farm_rent_income", "miscellaneous_income", "partnership_income", "s_corp_income", "passive_partnership_s_corp_income"]
FLOORED = ["employment_income_before_lsr", "self_employment_income_before_lsr", "sstb_self_employment_income_before_lsr", "taxable_interest_income",
           "qualified_dividend_income", "non_qualified_dividend_income", "long_term_capital_gains_before_response",
           "long_term_capital_gains_on_collectibles", "taxable_private_pension_income", "taxable_ira_distributions", "alimony_income", "salt_refund_income"]
COLUMNS = FLOORED + SIGNED
SE, SSTB = "self_employment_income_before_lsr", "sstb_self_employment_income_before_lsr"
ID = ["source_year", "source_household_id", "source_person_id"]
YEAR = 2026
OUTPUTS = ["dependent_income_tax", "income_tax", "adjusted_gross_income", "state_income_tax", "employee_payroll_tax", "self_employment_tax",
           "household_tax", "household_net_income", "taxable_income", "eitc", "ctc", "refundable_ctc", "snap", "ssi", "medicaid_cost", "aca_ptc", "household_benefits"]
REFORMS = {"ctc_fully_refundable": {"gov.irs.credits.ctc.refundable.fully_refundable": True}, "top_rate_39_6": {"gov.irs.income.bracket.rates.7": .396},
           "every_rate_plus_1": {f"gov.irs.income.bracket.rates.{i}": r for i, r in enumerate((.11, .13, .23, .25, .33, .36, .38), 1)}}


def route(unit, basis):
    b = pd.Series(np.asarray(basis, float)); g = b.groupby(np.asarray(unit))
    total, low, high = (g.transform(f).to_numpy() for f in ("sum", "min", "max")); b = b.to_numpy()
    return np.select([(low == 0) & (high == 0), (low < 0) & (high > 0), b == 0, np.isclose(b, total, rtol=1e-9, atol=0)],
                     ["first row", "mixed signs", "no amount", "only reporter"], "shared")


def repair(p, survey, steps):
    """Income columns after moving dependents' misplaced amounts to the head. p has unit, dep, head (row number of the unit's head)."""
    out = {}
    for c in COLUMNS:
        a = p[c].to_numpy(float).copy(); s = (survey[SE] + survey[SSTB] if c in (SE, SSTB) else survey[c]).to_numpy(float)
        r = route(p.unit, s if c in SIGNED else np.clip(s, 0, None))
        keep = a.copy(); d = p.copied.to_numpy() & p.dep.to_numpy() & (p["head"].to_numpy() >= 0)
        capped = np.where(np.sign(s) == np.sign(a), np.sign(a) * np.minimum(np.abs(a), np.abs(s)), 0.0)
        if "first row" in steps: m = d & (r == "first row"); keep[m] = 0.0
        if "only reporter" in steps: m = d & (r == "only reporter"); keep[m] = capped[m]
        if "survey cap" in steps: m = d & ~np.isin(r, ["first row", "only reporter"]); keep[m] = capped[m]
        moved = a - keep; np.add.at(keep, p["head"].to_numpy()[moved != 0], moved[moved != 0]); out[c] = keep
        before, after = (pd.Series(x).groupby(p.unit.to_numpy()).sum().to_numpy() for x in (a, keep))
        assert np.allclose(before, after, rtol=1e-9, atol=0.01), f"{c}: a unit's total changed"
    return out


def tables(path):
    with pd.HDFStore(path, "r") as s:
        return {k.strip("/"): s[k] for k in s.keys()}


def cut(t, households):
    p = t["person"][t["person"].person_household_id.isin(households)].reset_index(drop=True)
    out = {"person": p, "household": t["household"][t["household"].household_id.isin(households)].reset_index(drop=True)}
    for e in ("tax_unit", "spm_unit", "family", "marital_unit"):
        out[e] = t[e][t[e][f"{e}_id"].isin(p[f"person_{e}_id"])].reset_index(drop=True)
    return out


def measure(t, clone, reform=None):
    from policyengine_us import Microsimulation
    from policyengine_us.data.dataset_schema import USSingleYearDataset
    kwargs = {}
    if reform:
        from policyengine_core.reforms import Reform
        kwargs["reform"] = Reform.from_dict({k: {f"{YEAR}-01-01.2100-12-31": v} for k, v in reform.items()}, country_id="us")
    sim = Microsimulation(dataset=USSingleYearDataset(**{k: v.copy() for k, v in t.items()}, time_period=2024), **kwargs)
    out = {}
    for name in OUTPUTS:
        if name not in sim.tax_benefit_system.variables: out[name] = "not in this model"; continue
        s = sim.calculate(name, YEAR); v, w = np.asarray(s.values, float), np.asarray(s.weights, float)
        assert np.isfinite(v).all() and np.isfinite(w).all(), name
        out[name] = float(v @ w)
        if name == "household_net_income": out["households run"] = len(v)
        if name == "dependent_income_tax":
            assert (np.asarray(sim.populations["person"].ids) == t["person"].person_id.to_numpy()).all()
            out["paying_records"] = int((v > 0).sum())
            for k in sorted(set(clone.tolist())):
                n = int(((clone == k) & (v > 0)).sum()); out[f"dependent_income_tax, clone {k:g}"] = float((v * w)[clone == k].sum()) if n >= 30 or n == 0 else "under 30 records"
    pw = np.asarray(sim.calculate("person_weight", YEAR).values, float); kid = np.asarray(sim.calculate("age", YEAR).values, float) < 18
    poor = np.asarray(sim.calculate("spm_unit_is_in_spm_poverty", YEAR, map_to="person").values, float) > 0
    out["people in SPM poverty, m"], out["children in SPM poverty, m"] = float((pw * poor).sum() / 1e6), float((pw * poor * kid).sum() / 1e6)
    return out


def text(x): return x.map(lambda v: v.decode() if isinstance(v, bytes) else str(v))


def main(build, dense, target, *laws):
    started = time.monotonic(); t = tables(build); t.pop("_time_period"); p = t["person"]
    with pd.HDFStore(dense, "r") as s:
        q = s.select("person", columns=[*ID, "person_support_clone_index", *COLUMNS, "taxable_public_pension_income", "age", "is_female"]); q = q[q.person_support_clone_index == 0].copy()
    if "taxable_public_pension_income" not in p: q["taxable_private_pension_income"] = q.taxable_private_pension_income.astype(float) + q.taxable_public_pension_income.astype(float)
    q["source_person_id"] = text(q.source_person_id); q = q.set_index(ID); assert q.index.is_unique
    twin = q.reindex(pd.MultiIndex.from_arrays([p.source_year, p.source_household_id, text(p.source_person_id)])).reset_index(drop=True)
    missing = [k for k in ["age", "is_female"] + COLUMNS if k not in p]; print("not in this file:", missing, flush=True); p[[c for c in missing if c in COLUMNS]] = 0.0
    p[COLUMNS] = p[COLUMNS].apply(pd.to_numeric).fillna(0.0).astype(float); found = twin.age.notna().to_numpy()
    same = found & (twin.age.to_numpy(float) == p.age.to_numpy(float)) & (twin.is_female.to_numpy(float) == p.is_female.to_numpy(float))
    whole = pd.Series(same).groupby(p.person_tax_unit_id.to_numpy()).transform("all").to_numpy()
    survey = twin[COLUMNS].apply(pd.to_numeric).fillna(0.0).astype(float)
    original = (p.person_support_clone_index == 0).to_numpy()
    agree = {c: round(float(np.isclose(p[c].to_numpy()[original & same], survey[c].to_numpy()[original & same], rtol=1e-6, atol=.01).mean()), 5) for c in COLUMNS}
    weight = p.person_household_id.map(t["household"].set_index("household_id").household_weight).to_numpy(float)
    role = p.tax_unit_role_input.map(lambda v: v.decode() if isinstance(v, bytes) else str(v)).str.upper()
    assert role.isin(["HEAD", "SPOUSE", "DEPENDENT"]).all()
    work = p[COLUMNS].assign(unit=p.person_tax_unit_id, dep=role.eq("DEPENDENT"), copied=~original & whole)  # a unit that was not found does not change
    heads = pd.Series(np.flatnonzero(role.eq("HEAD")), index=p.person_tax_unit_id[role.eq("HEAD")]); assert heads.index.is_unique
    work["head"] = work.unit.map(heads).fillna(-1).astype(int)
    income = [c for c in p.columns if pd.api.types.is_numeric_dtype(p[c]) and p[c].dtype != bool and any(k in c for k in ("income", "gains", "social_security", "pension", "distribution", "unemployment", "compensation", "benefit", "gambling", "debt_relief", "conversion"))]
    earner = (p[income].abs().sum(axis=1) > 0).to_numpy()
    earner = earner | (p.age >= 15).to_numpy()  # some income is modeled, not stored, so take every dependent old enough to have it
    chosen = p.person_household_id[role.eq("DEPENDENT").to_numpy() & earner].unique()
    small = cut(t, chosen); rows = p.person_household_id.isin(chosen).to_numpy(); clone = p.person_support_clone_index.to_numpy()[rows]
    cases = {"as built": [], "first row": ["first row"], "only reporter": ["first row", "only reporter"], "survey cap": ["first row", "only reporter", "survey cap"]}
    dep, copied = role.eq("DEPENDENT").to_numpy(), ~original; held = p[COLUMNS].sum(axis=1).to_numpy(); b = lambda m, x=held: float((x * weight)[m].sum() / 1e9)
    linked = {"copied people": int(copied.sum()), "found with the same age and sex": int((copied & same).sum()), "found with another age or sex": int((copied & found & ~same).sum()),
              "in units found whole": int((copied & whole).sum()), "share of copied people in units found whole, by weight": round(float(weight[copied & whole].sum() / weight[copied].sum()), 4),
              "copied dependents hold, $bn": b(copied & dep), "of which in units found whole": b(copied & dep & whole), "the same people reported": b(copied & dep & whole, survey.sum(axis=1).to_numpy())}
    if "aca_take_up_draw" in t["tax_unit"]: small["tax_unit"]["aca_take_up_draw"] = -1.0
    result = {"what": __doc__.split("\n")[0], "year": YEAR, "households": int(len(chosen)), "units without a head": int((work["head"] < 0).sum()),
              "link to survey records": linked, "Marketplace price response in the file": "aca_take_up_draw" in t["tax_unit"], "survey amounts that agree between the builds, original records found in both": agree,
              "packages": {k: version(k) for k in ("policyengine-us", "policyengine-core", "policyengine")},
              "files": {n: hashlib.file_digest(open(f, "rb"), "sha256").hexdigest() for n, f in (("build", build), ("dense", dense), ("script", __file__))},
              "run": os.environ.get("GITHUB_RUN_ID"), "computed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "cases": {}}
    print(json.dumps(result, indent=1), flush=True)
    for name, steps in cases.items():
        new = repair(work, survey, steps); s = {k: v.copy() for k, v in small.items()}
        for c in COLUMNS: s["person"][c] = new[c][rows]
        result["cases"][name] = {"current law": measure(s, clone)}
        for label in laws: result["cases"][name][label] = measure(s, clone, REFORMS[label])
        print(name, json.dumps(result["cases"][name], indent=1), flush=True)
        json.dump(result, open(target, "w"), indent=1)
    print("seconds", round(time.monotonic() - started))


def selftest():
    p = pd.DataFrame({c: [0.0] * 7 for c in COLUMNS})
    p["unit"], p["dep"], p["copied"], p["head"] = [1, 1, 2, 2, 3, 3, 3], [True, False, False, True, False, True, True], [True] * 7, [1, 1, 2, 2, 4, 4, 4]
    survey = p[COLUMNS].copy(); w = "employment_income_before_lsr"
    p.loc[[0, 3, 4, 5], w] = [100.0, 90.0, 50.0, 70.0]; survey.loc[[3, 4, 5], w] = [30.0, 60.0, 40.0]; p.loc[0, "s_corp_income"] = -9.0
    a, b, c = (repair(p, survey, x) for x in (["first row"], ["first row", "only reporter"], ["first row", "only reporter", "survey cap"]))
    assert a[w].tolist() == [0, 100, 0, 90, 50, 70, 0] and a["s_corp_income"].tolist() == [0, -9, 0, 0, 0, 0, 0]
    assert b[w].tolist() == [0, 100, 60, 30, 50, 70, 0] and c[w].tolist() == [0, 100, 60, 30, 80, 40, 0], (b[w], c[w])
    # specified-service: the child reported 5 of ordinary self-employment, and the copy holds 80, all specified-service
    p[COLUMNS] = 0.0; survey = p[COLUMNS].copy(); p.loc[0, SSTB] = 80.0; survey.loc[0, SE] = 5.0
    assert repair(p, survey, ["first row"])[SSTB].tolist()[:2] == [80, 0] and repair(p, survey, ["first row", "only reporter"])[SSTB].tolist()[:2] == [5, 75]
    print("selftest ok")


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["--selftest"] else main(*sys.argv[1:])
