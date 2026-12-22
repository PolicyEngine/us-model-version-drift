"""Take income that the build put on dependents off them (microcosm#2105), using each copied person's own survey answers.

    python -B moves.py BUILD.h5 [OUT.csv]     what dependents hold, keep and lose, by kind of income. No simulation, totals only
    python -B moves.py --selftest

A copied record (person_support_clone_index above 0) still carries the person's raw survey answers, so no matching to the survey
record is needed and every copy is covered. A dependent on a copy keeps at most what they reported, with the same sign. The rest of
what they hold leaves them, and everything of a kind the survey doesn't ask about does. It either goes to the unit's head ("moved") or
is dropped ("dropped"). The two bracket what a rebuilt file would show: calibration fits adjusted gross income, which leaves dependents
out, to IRS totals, so moving overshoots it; it fits partnership and S corporation totals over everybody, so dropping undershoots those.
Left alone: Social Security, tuition, and the IRA and self-employed pension contributions, which a later step draws for each person.
What this is not: a rebuilt file. The prediction, the level pin and calibration aren't rerun. ACS records don't change.
"""
import os, sys
import numpy as np, pandas as pd

KEYS = ["person_id", "person_household_id", "person_tax_unit_id", "person_source_id", "person_support_clone_index", "tax_unit_role_input", "age"]
SE, SSTB = "self_employment_income_before_lsr", "sstb_self_employment_income_before_lsr"
ASKED = {  # the survey's columns, and the build's columns of that kind
    "wages": (["WSAL_VAL"], ["employment_income_before_lsr"]),
    "self-employment": (["SEMP_VAL"], [SE, SSTB]),
    "interest": (["INT_VAL"], ["taxable_interest_income"]),
    "dividends": (["DIV_VAL"], ["qualified_dividend_income", "non_qualified_dividend_income"]),
    "capital gains": (["CAP_VAL"], ["long_term_capital_gains_before_response", "short_term_capital_gains"]),
    "pensions": (["PNSN_VAL", "ANN_VAL"], ["taxable_private_pension_income", "tax_exempt_private_pension_income", "taxable_public_pension_income", "tax_exempt_public_pension_income"]),
    "retirement withdrawals": (["DST_VAL1", "DST_VAL2", "DST_VAL1_YNG", "DST_VAL2_YNG"], ["taxable_ira_distributions", "tax_exempt_ira_distributions", "taxable_401k_distributions", "taxable_403b_distributions", "keogh_distributions", "taxable_sep_distributions"]),
    "rent": (["RNT_VAL"], ["rental_income"]), "farm": (["FRSE_VAL"], ["farm_operations_income"]), "other": (["OI_VAL"], ["alimony_income", "miscellaneous_income"]),
}
NOT_ASKED = """tax_exempt_interest_income long_term_capital_gains_on_collectibles non_sch_d_capital_gains schedule_d_capital_gain_distributions alimony_expense salt_refund_income
charitable_cash_donations charitable_non_cash_donations real_estate_taxes home_mortgage_interest investment_interest_expense investment_income_elected_form_4952 student_loan_interest
educator_expense casualty_loss unreimbursed_business_employee_expenses estate_income farm_income farm_rent_income partnership_income s_corp_income passive_partnership_s_corp_income
partnership_self_employment_net_earnings qualified_bdc_income qualified_reit_and_ptp_income sstb_unadjusted_basis_qualified_property sstb_w2_wages_from_qualified_business
unadjusted_basis_qualified_property w2_wages_from_qualified_business""".split()
FLAGS = {"estate_income": "estate_income_would_be_qualified", "farm_operations_income": "farm_operations_income_would_be_qualified", "farm_rent_income": "farm_rent_income_would_be_qualified",
         "partnership_income": "partnership_s_corp_income_would_be_qualified", "s_corp_income": "partnership_s_corp_income_would_be_qualified", "rental_income": "rental_income_would_be_qualified",
         SE: "self_employment_income_would_be_qualified", SSTB: "sstb_self_employment_income_would_be_qualified"}
AMOUNTS = [c for _, cs in ASKED.values() for c in cs] + NOT_ASKED
RAW = [r for rs, _ in ASKED.values() for r in rs]


def text(s): return s.map(lambda v: v.decode() if isinstance(v, bytes) else str(v)).str.upper()


def number(s): return pd.to_numeric(s, errors="coerce").fillna(0).to_numpy(float)


def people(p):
    """Who is a dependent on a copy, and the row of each person's head."""
    role = text(p.tax_unit_role_input); assert role.isin(["HEAD", "SPOUSE", "DEPENDENT"]).all(), role.unique()[:6]
    unit, copy, dep, heads = p.person_tax_unit_id.to_numpy(), p.person_support_clone_index.to_numpy(int) > 0, role.eq("DEPENDENT").to_numpy(), np.flatnonzero(role.eq("HEAD"))
    assert not pd.Series(unit[heads]).duplicated().any(), "a unit with two heads"
    head = pd.Series(heads, index=unit[heads]).reindex(unit).to_numpy(float); none = copy & dep & np.isnan(head)
    if none.any(): print("copied dependents in a unit with no head, left alone:", int(none.sum()))
    return dict(copy=copy, dep=dep, off=copy & dep & ~none, head=np.nan_to_num(head).astype(int))


def leaving(p, who):
    """For each column, the share of what each person holds that leaves them: 0 for everybody but a dependent on a copy."""
    share, checks = {}, {}
    for kind, (raws, cols) in ASKED.items():
        lost = [r for r in raws if r not in p]; assert not lost, f"{kind}: the file doesn't carry {lost}"
        cols = [c for c in cols if c in p]
        if not cols: continue
        said, held = sum(number(p[r]) for r in raws), sum(number(p[c]) for c in cols); own = ~who["copy"] & (said != 0)
        # the build carries a fixed fraction of some answers (part of interest is tax-exempt), so read the fraction off the survey half
        f = float(np.median(held[own] / said[own])) if own.any() else 1.0; f = f if f > 0 else 1.0
        checks[kind] = (round(f, 4), round(float(np.isclose(held[own], f * said[own], rtol=.01, atol=1).mean()), 4) if own.any() else None)
        same = (said * held > 0); keep = np.where(same, np.minimum(1, np.divide(np.abs(f * said), np.abs(held), out=np.zeros(len(p)), where=held != 0)), 0.0)
        for c in cols: share[c] = np.where(who["off"], np.where(keep > 0.999, 0.0, 1 - keep), 0.0)
    for c in NOT_ASKED:
        if c in p: share[c] = np.where(who["off"], 1.0, 0.0)
    return share, checks


def after(x, share, who, to):
    """The column once the amounts leave. x may be in another year's dollars: a share is a share."""
    x = np.asarray(x, float); go = x * share; out = x - go
    if to == "moved": np.add.at(out, who["head"][go != 0], go[go != 0])
    return out


def flags_after(values, share, who, to):
    """A head who held none of a kind of business income takes the dependent's qualified-income flag along with the amount."""
    out = {}
    if to != "moved": return out
    for c, flag in FLAGS.items():
        if c not in values or flag not in values: continue
        x, y = np.asarray(values[c], float), out.get(flag, np.asarray(values[flag], bool).copy()); rows = np.flatnonzero((x * share[c]) != 0); rows = rows[x[who["head"][rows]] == 0]
        got = pd.Series(np.asarray(values[flag], bool)[rows]).groupby(who["head"][rows]).any(); y[got.index.to_numpy()] = got.to_numpy(); out[flag] = y
    return out


def selftest():
    # unit 1 survey, unit 2 its copy (the child listed first), unit 3 a copy whose survey record is gone. The child reported pay of 9
    p = pd.DataFrame(dict(person_id=range(6), person_household_id=[1, 1, 2, 2, 3, 3], person_tax_unit_id=[1, 1, 2, 2, 3, 3], person_source_id=[1, 2, 1, 2, 5, 6], person_support_clone_index=[0, 0, 1, 1, 1, 1],
                          tax_unit_role_input=[b"DEPENDENT", b"HEAD"] * 3, age=[9., 40] * 3))
    for r in RAW: p[r] = 0.0
    p["WSAL_VAL"] = [9., 50, 9, 50, 9, 50]; p["employment_income_before_lsr"] = [9., 50, 9, 50, 30, 70]
    p["INT_VAL"] = [100., 0, 100, 0, 100, 0]; p["taxable_interest_income"] = [68., 0, 68, 0, 200, 0]
    p["partnership_income"] = [0., 0, 80, 0, -30, 5]; p["partnership_s_corp_income_would_be_qualified"] = [False, False, True, False, True, False]
    p["SEMP_VAL"] = [5., 0, 5, 0, 5, 0]; p[SE] = [5., 0, 0, 0, 5, 0]; p[SSTB] = [0., 0, 80, 0, 0, 0]; p["RNT_VAL"] = [-4., 0, -4, 0, 4, 0]; p["rental_income"] = [-4., 0, -10, 0, -6, 1]
    who = people(p); s, checks = leaving(p, who); m = {c: after(p[c], s[c], who, "moved") for c in s}; d = {c: after(p[c], s[c], who, "dropped") for c in s}
    ok = lambda got, want: np.testing.assert_allclose(got, want, atol=1e-9)
    ok(m["employment_income_before_lsr"], [9, 50, 9, 50, 9, 91]); ok(d["employment_income_before_lsr"], [9, 50, 9, 50, 9, 70]); assert checks["interest"][0] == 0.68
    ok(m["taxable_interest_income"], [68, 0, 68, 0, 68, 132]); ok(m["partnership_income"], [0, 0, 0, 80, 0, -25]); ok(d["partnership_income"], [0, 0, 0, 0, 0, 5])
    ok(m[SSTB], [0, 0, 5, 75, 0, 0]); ok(m[SE], [5, 0, 0, 0, 5, 0]); ok(m["rental_income"], [-4, 0, -4, -6, 0, -5])
    f = flags_after(p, s, who, "moved")["partnership_s_corp_income_would_be_qualified"]; assert list(f) == [False, False, True, True, True, False], f  # unit 3's head had some already
    ok(after(2 * p["employment_income_before_lsr"], s["employment_income_before_lsr"], who, "moved"), [18, 100, 18, 100, 18, 182])
    rng = np.random.default_rng(3)
    for _ in range(300):
        q = p.copy()
        for c in RAW + [c for c in AMOUNTS if c in q]: q[c] = np.where(rng.random(6) < .4, 0, rng.integers(-50, 50, 6)).astype(float)
        s, _ = leaving(q, who)
        for c in s:
            x, y, z = q[c].to_numpy(), after(q[c], s[c], who, "moved"), after(q[c], s[c], who, "dropped"); ok(np.bincount(q.person_tax_unit_id, y), np.bincount(q.person_tax_unit_id, x))
            assert list(y[:2]) == list(x[:2]) and (np.abs(z) <= np.abs(x)).all() and list(z[[3, 5]]) == list(x[[3, 5]]) and ((s[c] >= 0) & (s[c] <= 1)).all()
    print("selftest ok")


def table(path, out=None):
    import routes_sliced
    with routes_sliced.Sliced(path, "r") as s:
        have = list(s.select("person", start=0, stop=1).columns); cols = [c for c in AMOUNTS if c in have]; flags = [f for f in dict.fromkeys(FLAGS.values()) if f in have]
        p = s.select("person", columns=KEYS + RAW + cols + flags); h = s.select("household", columns=["household_id", "household_source_id", "household_weight"]).set_index("household_id"); w = p.person_household_id.map(h.household_weight).to_numpy(float)
        who = people(p); share, checks = leaving(p, who); survey, copies = who["dep"] & ~who["copy"], who["dep"] & who["copy"]; b = lambda x, m: float((np.asarray(x, float) * w)[m].sum() / 1e9)
        print("not in this file:", [c for c in AMOUNTS if c not in have]); print("answer to column, on the survey half: fraction carried, share of people it fits:", checks)
        print("dependents, millions: survey", round(w[survey].sum() / 1e6, 2), "copies", round(w[copies].sum() / 1e6, 2))
        rows = [dict(column=c, survey_dependents=b(number(p[c]), survey), copied_dependents=b(number(p[c]), copies), leaves=b(number(p[c]) * share[c], copies), leaves_size=b(np.abs(number(p[c])) * share[c], copies),
                     records=int(((number(p[c]) * share[c]) != 0).sum()), largest_record=float(np.abs(number(p[c]) * share[c] * w).max() / 1e9), everybody=b(number(p[c]), np.ones(len(p), bool))) for c in cols]
        t = pd.DataFrame(rows).set_index("column"); pd.set_option("display.width", 220); pd.set_option("display.max_rows", 200); print(t.round(3).to_string())
        # does the raw answer agree with the survey record, where that is in the file?
        key = pd.MultiIndex.from_arrays([p.person_household_id.map(h.household_source_id).to_numpy(), p.person_source_id.to_numpy()]); at = pd.Series(np.arange(len(p))[~who["copy"]], index=key[~who["copy"]])
        twin = at.reindex(key).to_numpy(float) if at.index.is_unique else np.full(len(p), np.nan); m = copies & ~np.isnan(twin); print("copied dependents with their survey record in the file, by weight:", round(w[m].sum() / w[copies].sum(), 4))
        for kind, (raws, cs) in ASKED.items():
            cs = [c for c in cs if c in p]; r = np.flatnonzero(m); said, held = sum(number(p[x]) for x in raws)[r] * checks[kind][0], sum(number(p[c]) for c in cs)[twin[r].astype(int)]
            print(f"  {kind}: raw answer {(said * w[r]).sum() / 1e9:.3f}bn, survey record {(held * w[r]).sum() / 1e9:.3f}bn, same for {np.isclose(said, held, rtol=.01, atol=1)[(said != 0) | (held != 0)].mean() if ((said != 0) | (held != 0)).any() else float('nan'):.3f} of holders")
        known = set(KEYS + RAW + AMOUNTS); left = [c for c in have if c not in known and c == c.lower() and not c.endswith(("_id", "_weight"))]; print("other columns where dependents' totals per head differ between the halves by over $20 a head:")
        for i in range(0, len(left), 25):
            q = s.select("person", columns=left[i:i + 25])
            for c in q:
                if q[c].dtype.kind not in "fiu": continue
                x = number(q[c]); a, z = (x * w)[survey].sum() / w[survey].sum(), (x * w)[copies].sum() / w[copies].sum()
                if abs(a - z) > 20: print(f"  {c}: survey {a:.0f}, copies {z:.0f} a head")
        if out: t.round(6).to_csv(out)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    selftest() if sys.argv[1:] == ["--selftest"] else table(*sys.argv[1:3])
