"""Give each dependent on a copied record the income they reported, and take the rest off them (microcosm#2105).

    python -B moves.py BUILD.h5 [OUT.csv]     what dependents hold, lose and get back, by column. No simulation, totals only
    python -B moves.py --selftest

A copied record (person_support_clone_index above 0) still carries the person's raw survey answers, so no matching to the survey
record is needed and every copy is covered. After the change a dependent on a copy holds what they reported, kind by kind, and none
of what the survey doesn't ask about. Two arms differ in where the rest goes:
  moved     it goes to the unit's head
  dropped   income leaves the file. Deductions still go to the head: the model already counts a dependent's mortgage interest, gifts,
            property tax, casualty loss and employee expenses on the parents' return, and a rebuilt file keeps them there
Calibration fits adjusted gross income, which leaves dependents out, to IRS totals, and partnership and S corporation income over
everybody, so a rebuilt file's totals should fall between the two for most results. Neither arm is a rebuilt file: the prediction, the
level pin and calibration aren't rerun.
Where a dependent holds less than they reported, the difference is given back in both arms and nobody pays for it, because in the real
fix the filers keep the whole predicted amount. So the moved arm's total rises by what is given back.
Left as they are: Social Security, tuition, pension contributions, bank and stock assets, last year's self-employment, health
premiums, and every ACS and survey record.
"""
import os, sys
import numpy as np, pandas as pd

KEYS = ["person_id", "person_household_id", "person_tax_unit_id", "person_source_id", "person_support_clone_index", "tax_unit_role_input", "age"]
SE, SSTB, IS_SSTB = "self_employment_income_before_lsr", "sstb_self_employment_income_before_lsr", "business_is_sstb"
PUBLIC, FEDERAL = "taxable_public_pension_income", "taxable_federal_pension_income"
# kind: the raw survey answers, the build's untaxed part of them (each person's own on a copy too), the build's columns
ASKED = {
    "wages": (["WSAL_VAL"], [], ["employment_income_before_lsr"]),
    "self-employment": (["SEMP_VAL"], [], [SE, SSTB]),
    "interest": (["INT_VAL"], [], ["taxable_interest_income"]),
    "dividends": (["DIV_VAL"], [], ["qualified_dividend_income", "non_qualified_dividend_income"]),
    "capital gains": (["CAP_VAL"], [], ["long_term_capital_gains_before_response", "short_term_capital_gains"]),
    "pensions": (["PNSN_VAL", "ANN_VAL"], ["tax_exempt_private_pension_income", "tax_exempt_public_pension_income"], ["taxable_private_pension_income", PUBLIC]),
    "rent": (["RNT_VAL"], [], ["rental_income"]), "farm": (["FRSE_VAL"], [], ["farm_operations_income"]),
}
CODED = {  # one answer split by a type code: kind -> (code, column)
    "401(k)": (1, "taxable_401k_distributions"), "403(b)": (2, "taxable_403b_distributions"), "IRA": (4, "taxable_ira_distributions"),
    "Keogh": (5, "keogh_distributions"), "SEP": (6, "taxable_sep_distributions"),
}
SLOTS = ["1", "2", "1_YNG", "2_YNG"]
DEDUCTIONS = """alimony_expense charitable_cash_donations charitable_non_cash_donations real_estate_taxes home_mortgage_interest investment_interest_expense
investment_income_elected_form_4952 student_loan_interest educator_expense casualty_loss unreimbursed_business_employee_expenses""".split()
NOT_ASKED = """tax_exempt_interest_income long_term_capital_gains_on_collectibles non_sch_d_capital_gains schedule_d_capital_gain_distributions salt_refund_income estate_income farm_income
farm_rent_income partnership_income s_corp_income passive_partnership_s_corp_income partnership_self_employment_net_earnings qualified_bdc_income qualified_reit_and_ptp_income
sstb_unadjusted_basis_qualified_property sstb_w2_wages_from_qualified_business unadjusted_basis_qualified_property w2_wages_from_qualified_business""".split() + DEDUCTIONS
OTHER = ["alimony_income", "miscellaneous_income"]  # OI_VAL, by OI_OFF: 20 is alimony, 12 strike benefits, the rest miscellaneous
FLAGS = {"estate_income": "estate_income_would_be_qualified", "farm_operations_income": "farm_operations_income_would_be_qualified", "farm_rent_income": "farm_rent_income_would_be_qualified",
         "partnership_income": "partnership_s_corp_income_would_be_qualified", "s_corp_income": "partnership_s_corp_income_would_be_qualified", "rental_income": "rental_income_would_be_qualified",
         SE: "self_employment_income_would_be_qualified", SSTB: "sstb_self_employment_income_would_be_qualified"}
FLAG_COLUMNS = [*dict.fromkeys(FLAGS.values()), IS_SSTB]
AMOUNTS = [c for _, _, cs in ASKED.values() for c in cs] + [c for _, c in CODED.values()] + OTHER + [FEDERAL] + NOT_ASKED
UNTAXED = [c for _, ls, _ in ASKED.values() for c in ls]
RAW = [r for rs, _, _ in ASKED.values() for r in rs] + [f"DST_{k}{s}" for s in SLOTS for k in ("SC", "VAL")] + ["OI_VAL", "OI_OFF"]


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


def answers(p):
    """What each person told the survey, for the kinds the build carries: {kind: (amount, columns)}."""
    lost = [r for r in RAW if r not in p]; assert not lost, f"the file doesn't carry {lost}"
    out = {k: (sum(number(p[r]) for r in raws) - sum((number(p[c]) for c in less if c in p), np.zeros(len(p))), [c for c in cols if c in p]) for k, (raws, less, cols) in ASKED.items()}
    for k, (code, c) in CODED.items(): out[k] = (sum(np.where(number(p[f"DST_SC{s}"]) == code, number(p[f"DST_VAL{s}"]), 0.0) for s in SLOTS), [c] if c in p else [])
    off = number(p.OI_OFF); out["alimony"] = (np.where(off == 20, number(p.OI_VAL), 0.0), [c for c in OTHER[:1] if c in p]); out["miscellaneous"] = (np.where((off != 20) & (off != 12), number(p.OI_VAL), 0.0), [c for c in OTHER[1:] if c in p])
    return {k: v for k, v in out.items() if v[1]}


def plan(p, who):
    """For each column: the share of what a person holds that leaves them, and the dollars given back. Nothing for anybody but a dependent on a copy."""
    share, back, checks, off = {}, {}, {}, who["off"]
    for kind, (said, cols) in answers(p).items():
        x = {c: number(p[c]) for c in cols}; held = sum(x.values()); both = ~who["copy"] & (said != 0) & (held != 0); asked = ~who["copy"] & ((said != 0) | (held != 0))
        # the build carries a fixed fraction of interest, and drops some small amounts later, so read the fraction off those who hold any
        f = float(np.median(held[both] / said[both])) if both.any() else 1.0; assert f > 0, (kind, f); own = f * said
        checks[kind] = (round(f, 4), round(float(np.isclose(held[asked], own[asked], rtol=.01, atol=1).mean()), 4) if asked.any() else None)
        same = own * held > 0; ratio = np.where(same, np.divide(own, held, out=np.ones(len(p)), where=held != 0), 0.0); ratio = np.where(np.abs(ratio - 1) < 1e-3, 1.0, ratio)
        weight = {c: np.abs(v[both]).sum() for c, v in x.items()}; whole = sum(weight.values())
        for c, v in x.items():  # where they hold none of the right sign, split what they reported as the survey half does
            split = weight[c] / whole if whole else float(c == cols[0]); share[c] = np.where(off, 1 - np.minimum(1, ratio), 0.0); back[c] = np.where(off, np.where(same, v * np.maximum(0, ratio - 1), own * split), 0.0)
    if FEDERAL in p:  # a part of the public pension, so it leaves in the same proportion
        share[FEDERAL], back[FEDERAL] = (share[PUBLIC] if PUBLIC in share else np.where(off, 1.0, 0.0)), np.zeros(len(p))
    for c in NOT_ASKED:
        if c in p: share[c], back[c] = np.where(off, 1.0, 0.0), np.zeros(len(p))
    return share, back, checks


def after(c, x, share, back, who, to, factor=1.0):
    """Column c once the amounts leave. x may be in another year's dollars, factor times the file's."""
    x = np.asarray(x, float); go = x * share[c]; out = x - go + back[c] * factor
    if to == "moved" or c in DEDUCTIONS: np.add.at(out, who["head"][go != 0], go[go != 0])
    return out


def flags_after(values, share, who, to):
    """A head who held no income that a qualified-income flag covers takes the dependent's flag with the amount. A head with no business income
    at all takes the service-business flag. A dependent keeps no service-business flag: the build gives them none."""
    out, seen = {}, set()
    if IS_SSTB in values: y = np.asarray(values[IS_SSTB], bool).copy(); y[who["off"]] = False; out[IS_SSTB] = y
    if to != "moved": return out
    amount = {c: np.asarray(values[c], float) for c in FLAGS if c in values}; none = ~np.any([v != 0 for v in amount.values()], axis=0) if amount else None
    for c, flag in FLAGS.items():
        if c not in amount: continue
        rows = np.flatnonzero((amount[c] * share[c]) != 0); to_head = who["head"][rows]
        if flag in values:
            free = np.all([amount[k][to_head] == 0 for k, f in FLAGS.items() if f == flag and k in amount], axis=0); y = out.get(flag, np.asarray(values[flag], bool).copy()); r, h = rows[free], to_head[free]
            got = pd.Series(np.asarray(values[flag], bool)[r], dtype=bool).groupby(h).any(); y[got.index.to_numpy()] = got.to_numpy() | (y[got.index.to_numpy()] & (flag in seen)); out[flag] = y; seen.add(flag)
        if IS_SSTB in values: hit = none[to_head] & np.asarray(values[IS_SSTB], bool)[rows]; out[IS_SSTB][to_head[hit]] = True
    return out


def selftest():
    # unit 1 survey, unit 2 its copy (the child listed first), unit 3 a copy whose survey record is gone. The child reported pay of 9
    p = pd.DataFrame(dict(person_id=range(6), person_household_id=[1, 1, 2, 2, 3, 3], person_tax_unit_id=[1, 1, 2, 2, 3, 3], person_source_id=[1, 2, 1, 2, 5, 6], person_support_clone_index=[0, 0, 1, 1, 1, 1],
                          tax_unit_role_input=[b"DEPENDENT", b"HEAD"] * 3, age=[9., 40] * 3))
    for r in RAW + AMOUNTS + UNTAXED: p[r] = 0.0
    for f in FLAG_COLUMNS: p[f] = False
    p["WSAL_VAL"] = [9., 50, 9, 50, 9, 50]; p["employment_income_before_lsr"] = [9., 50, 4, 60, 30, 70]
    p["INT_VAL"] = [100., 0, 100, 0, 100, 0]; p["taxable_interest_income"] = [68., 0, 68, 0, 200, 0]
    p["DIV_VAL"] = [10., 0, 10, 0, 10, 0]; p["qualified_dividend_income"] = [8., 0, 0, 0, 80, 1]; p["non_qualified_dividend_income"] = [2., 0, 0, 0, 20, 0]
    p["partnership_income"] = [0., 0, 80, 0, -30, 5]; p["partnership_s_corp_income_would_be_qualified"] = [False, False, True, False, True, False]; p[IS_SSTB] = [False, False, True, False, True, False]
    p["SEMP_VAL"] = [5., 0, 5, 0, 5, 0]; p[SE] = [5., 0, 0, 0, 5, 0]; p[SSTB] = [0., 0, 80, 0, 0, 0]; p["RNT_VAL"] = [-4., 0, -4, 0, 4, 0]; p["rental_income"] = [-4., 0, -10, 0, -6, 1]
    p["PNSN_VAL"] = [0., 100, 20, 0, 0, 0]; p["tax_exempt_private_pension_income"] = [0., 41, 8, 0, 0, 0]; p["taxable_private_pension_income"] = [0., 59, 40, 0, 0, 0]; p[PUBLIC] = [0., 0, 0, 0, 50, 0]; p[FEDERAL] = [0., 0, 0, 0, 30, 0]
    p["DST_SC1"] = [6., 0, 6, 0, 7, 0]; p["DST_VAL1"] = [3., 0, 3, 0, 9, 0]; p["taxable_sep_distributions"] = [3., 0, 13, 0, 8, 0]; p["OI_OFF"] = [20., 0, 20, 0, 12, 0]; p["OI_VAL"] = [7., 0, 7, 0, 7, 0]; p["alimony_income"] = [7., 0, 0, 0, 2, 0]
    p["home_mortgage_interest"] = [0., 0, 0, 5, 11, 0]
    who = people(p); s, b, checks = plan(p, who); m = {c: after(c, p[c], s, b, who, "moved") for c in s}; d = {c: after(c, p[c], s, b, who, "dropped") for c in s}
    ok = lambda got, want: np.testing.assert_allclose(got, want, atol=1e-9); w = "employment_income_before_lsr"
    ok(m[w], [9, 50, 9, 60, 9, 91]); ok(d[w], [9, 50, 9, 60, 9, 70]); assert checks["interest"] == (0.68, 1.0), checks
    ok(m["taxable_interest_income"], [68, 0, 68, 0, 68, 132]); ok(m["partnership_income"], [0, 0, 0, 80, 0, -25]); ok(d["partnership_income"], [0, 0, 0, 0, 0, 5])
    ok(m["qualified_dividend_income"], [8, 0, 8, 0, 8, 73]); ok(m["non_qualified_dividend_income"], [2, 0, 2, 0, 2, 18])  # none held: split as the survey half does
    ok(m[SSTB], [0, 0, 5, 75, 0, 0]); ok(m[SE], [5, 0, 0, 0, 5, 0]); ok(m["rental_income"], [-4, 0, -4, -6, 4, -5]); ok(d["rental_income"], [-4, 0, -4, 0, 4, 1])
    ok(m["taxable_private_pension_income"], [0, 59, 12, 28, 0, 0]); ok(m[PUBLIC], [0, 0, 0, 0, 0, 50]); ok(m[FEDERAL], [0, 0, 0, 0, 0, 30]); ok(d[FEDERAL], [0] * 6)
    ok(m["taxable_sep_distributions"], [3, 0, 3, 10, 0, 8]); ok(m["alimony_income"], [7, 0, 7, 0, 0, 2]); ok(m["home_mortgage_interest"], [0, 0, 0, 5, 0, 11]); ok(d["home_mortgage_interest"], [0, 0, 0, 5, 0, 11])
    f = flags_after(p, s, who, "moved"); assert list(f["partnership_s_corp_income_would_be_qualified"]) == [False, False, True, True, True, False], f  # unit 3's head had some already
    q = p.copy(); q["s_corp_income"] = [0., 0, 0, 0, 0, 200]; q["partnership_income"] = [0., 0, 0, 0, 30, 0]; q["partnership_s_corp_income_would_be_qualified"] = [False] * 5 + [True]; sq, _, _ = plan(q, who)
    assert flags_after(q, sq, who, "moved")["partnership_s_corp_income_would_be_qualified"][5]  # their own S corporation keeps its flag
    assert list(f[IS_SSTB]) == [False, False, False, True, False, False] and list(flags_after(p, s, who, "dropped")[IS_SSTB]) == [False] * 6
    ok(after(w, 2 * p[w], s, b, who, "moved", 2.0), [18, 100, 18, 120, 18, 182])
    rng = np.random.default_rng(3); order = rng.permutation(6)
    for i in range(300):
        q = p.copy()
        for c in RAW + AMOUNTS: q[c] = np.where(rng.random(6) < .4, 0, rng.integers(-50, 50, 6)).astype(float)
        for c in [f"DST_SC{s}" for s in SLOTS]: q[c] = rng.integers(0, 8, 6).astype(float)
        q["OI_OFF"] = rng.choice([0., 12, 20], 6)
        for said, cols in answers(q).values():  # the survey half carries its answers
            q.loc[:1, cols] = 0.0; q.loc[:1, cols[0]] = said[:2]
        if i % 2: q = q.iloc[order].reset_index(drop=True).set_index(pd.Index(range(50, 56)))
        who = people(q); s, b, _ = plan(q, who); said = answers(q)
        for c in s:
            x, y, z = q[c].to_numpy(), after(c, q[c], s, b, who, "moved"), after(c, q[c], s, b, who, "dropped"); unit = q.person_tax_unit_id.to_numpy(); still = ~who["off"] & (~np.isin(np.arange(6), who["head"][who["off"]]))
            ok(np.bincount(unit, y), np.bincount(unit, x + b[c])); ok(y[who["off"]], z[who["off"]]); assert list(y[still]) == list(x[still]) and (c in DEDUCTIONS or list(z[~who["off"]]) == list(x[~who["off"]])) and ((s[c] >= 0) & (s[c] <= 1)).all()
        for amount, cols in said.values(): ok(sum(after(c, q[c], s, b, who, "dropped") for c in cols)[who["off"]], amount[who["off"]])  # exactly what they reported
    print("selftest ok")


def table(path, out=None):
    import routes_sliced
    with routes_sliced.Sliced(path, "r") as s:
        have = list(s.select("person", start=0, stop=1).columns); cols = [c for c in AMOUNTS if c in have]; flags = [f for f in FLAG_COLUMNS if f in have]
        p = s.select("person", columns=KEYS + RAW + [c for c in UNTAXED if c in have] + cols + flags); h = s.select("household", columns=["household_id", "household_weight"]).set_index("household_id"); w = p.person_household_id.map(h.household_weight).to_numpy(float)
        who = people(p); share, back, checks = plan(p, who); survey, copies = who["dep"] & ~who["copy"], who["dep"] & who["copy"]; b = lambda x, m: float((np.asarray(x, float) * w)[m].sum() / 1e9); every = np.ones(len(p), bool)
        print("not in this file:", [c for c in AMOUNTS if c not in have]); print("answer to column, on the survey half: fraction carried, share of people it fits:", checks)
        print("dependents, millions: survey", round(w[survey].sum() / 1e6, 2), "copies", round(w[copies].sum() / 1e6, 2))
        rows = []
        for c in cols:
            x = number(p[c]); go = x * share[c]; rows.append(dict(column=c, survey_dependents=b(x, survey), copied_dependents=b(x, copies), leaves=b(go, copies), given_back=b(back[c], copies), after=b(x - go + back[c], copies), leaves_size=b(np.abs(go), copies),
                             records_losing=int((go != 0).sum()), records_given=int((back[c] != 0).sum()), largest_loss=float(np.abs(go * w).max() / 1e9), everybody=b(x, every)))
        t = pd.DataFrame(rows).set_index("column"); pd.set_option("display.width", 240); pd.set_option("display.max_rows", 200); pd.set_option("display.max_columns", 20); print(t.round(3).to_string())
        if out: t.round(6).to_csv(out)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    selftest() if sys.argv[1:] == ["--selftest"] else table(*sys.argv[1:3])
