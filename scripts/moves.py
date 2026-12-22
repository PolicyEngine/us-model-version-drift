"""Give each dependent on a copied record the income they reported, and take the rest off them (microcosm#2105).

    python -B moves.py BUILD.h5 [OUT.csv]     what dependents hold, lose and get back, by column. No simulation, totals only
    python -B moves.py --selftest

A copied record (person_support_clone_index above 0) still carries the person's raw survey answers, so no matching to the survey
record is needed and every copy is covered (a file with copied ACS rows, which have no such answers, stops the run). After the change a
dependent on a copy holds what they reported in each column listed below, in the file's own dollars and within 0.1%, and none of the
listed amounts the survey doesn't ask about (a dependent in a unit with no head is left alone, and counted). Two arms differ in where the rest goes:
  moved     to the unit's head
  dropped   income leaves the file. Deductions still go to the head. The model already counts a dependent's mortgage and investment interest,
            gifts, property tax, casualty loss and employee expenses on the parents' return. It doesn't count their alimony paid, student loan
            interest, educator expenses or Form 4952 election there, so those four change parents' tax a little in this arm too
These are two ways to take the income off dependents, on the build's own weights. Neither is a rebuilt file, and a rebuilt file can fall
outside them: the prediction, the level pin and calibration aren't rerun.
Where a dependent holds less than they reported, the difference is given back in both arms and nobody pays for it, because in the real
fix the filers keep the whole predicted amount. So the moved arm's total rises by what is given back.
Left as they are: tuition, pension contributions, bank and stock assets, last year's self-employment, health premiums, disability benefits,
workers' compensation, child support paid and received, care expenses, and every ACS and survey record. Everything that moves goes to the head, also where only the spouse has that kind of income.
"""
import os, sys
import numpy as np, pandas as pd

KEYS = ["person_id", "person_household_id", "person_tax_unit_id", "person_source_id", "person_support_clone_index", "tax_unit_role_input", "age"]
SE, SSTB, IS_SSTB = "self_employment_income_before_lsr", "sstb_self_employment_income_before_lsr", "business_is_sstb"
PUBLIC, FEDERAL = "taxable_public_pension_income", "taxable_federal_pension_income"
# answer (a raw survey column, or for pensions the untaxed part, which a copy keeps from the survey) -> the build's columns, each a fixed fraction of it
ASKED = {
    "WSAL_VAL": ["employment_income_before_lsr"], "SEMP_VAL": [SE, SSTB], "INT_VAL": ["taxable_interest_income"], "DIV_VAL": ["qualified_dividend_income", "non_qualified_dividend_income"],
    "CAP_VAL": ["long_term_capital_gains_before_response", "short_term_capital_gains"], "RNT_VAL": ["rental_income"], "FRSE_VAL": ["farm_operations_income"],
    "tax_exempt_private_pension_income": ["taxable_private_pension_income"], "tax_exempt_public_pension_income": [PUBLIC],
}
CODED = {1: "taxable_401k_distributions", 2: "taxable_403b_distributions", 4: "taxable_ira_distributions", 5: "keogh_distributions", 6: "taxable_sep_distributions"}  # DST_VAL by DST_SC
SLOTS = ["1", "2", "1_YNG", "2_YNG"]
OTHER = ["alimony_income", "miscellaneous_income"]  # OI_VAL, by OI_OFF: 20 is alimony, 12 strike benefits, the rest miscellaneous
SOCIAL = ["social_security_retirement", "social_security_disability", "social_security_survivors", "social_security_dependents"]  # SS_VAL, by RESNSS1, RESNSS2 and age, as cps_carried.py types it
DEDUCTIONS = """alimony_expense charitable_cash_donations charitable_non_cash_donations real_estate_taxes home_mortgage_interest investment_interest_expense
investment_income_elected_form_4952 student_loan_interest educator_expense casualty_loss unreimbursed_business_employee_expenses""".split()
NOT_ASKED = """tax_exempt_interest_income long_term_capital_gains_on_collectibles non_sch_d_capital_gains schedule_d_capital_gain_distributions salt_refund_income estate_income farm_income
farm_rent_income partnership_income s_corp_income passive_partnership_s_corp_income partnership_self_employment_net_earnings qualified_bdc_income qualified_reit_and_ptp_income
sstb_unadjusted_basis_qualified_property sstb_w2_wages_from_qualified_business unadjusted_basis_qualified_property w2_wages_from_qualified_business""".split() + DEDUCTIONS
FLAGS = {"estate_income": "estate_income_would_be_qualified", "farm_operations_income": "farm_operations_income_would_be_qualified", "farm_rent_income": "farm_rent_income_would_be_qualified",
         "partnership_income": "partnership_s_corp_income_would_be_qualified", "s_corp_income": "partnership_s_corp_income_would_be_qualified", "rental_income": "rental_income_would_be_qualified",
         SE: "self_employment_income_would_be_qualified", SSTB: "sstb_self_employment_income_would_be_qualified"}
FLAG_COLUMNS = [*dict.fromkeys(FLAGS.values()), IS_SSTB]
AMOUNTS = [c for cs in ASKED.values() for c in cs] + [*CODED.values()] + OTHER + SOCIAL + [FEDERAL] + NOT_ASKED
UNTAXED = [a for a in ASKED if a.startswith("tax_exempt")]
RAW = [a for a in ASKED if a not in UNTAXED] + [f"DST_{k}{s}" for s in SLOTS for k in ("SC", "VAL")] + ["OI_VAL", "OI_OFF", "SS_VAL", "RESNSS1", "RESNSS2", "A_AGE"]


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


def reported(p, who):
    """What each person told the survey, in the build's columns and dollars: {column: amount}. And how well that fits the survey half."""
    lost = [r for r in RAW if r not in p]; assert not lost, f"the file doesn't carry {lost}"
    own, checks, survey = {}, {}, ~who["copy"]
    for a, cols in ASKED.items():
        cols = [c for c in cols if c in p]
        if not cols: continue
        assert a in p, f"the file carries {cols} but not {a}"
        said = number(p[a])
        for c in cols:  # the build carries a fixed fraction, and may drop some small amounts later, so read it off those who hold any
            x = number(p[c]); m = survey & (said != 0) & (x != 0); own[c] = said * (float(np.median(x[m] / said[m])) if m.any() else float(cols[0] == c and c not in (SSTB, *UNTAXED)))
    if SSTB in own: assert not own[SSTB].any(), "a survey record holds service-business income: SEMP_VAL would count twice"
    code = {s: number(p[f"DST_SC{s}"]) for s in SLOTS}
    for k, c in CODED.items():
        if c in p: own[c] = sum(np.where(code[s] == k, number(p[f"DST_VAL{s}"]), 0.0) for s in SLOTS)
    other, off = number(p.OI_VAL), number(p.OI_OFF)
    for c, m in zip(OTHER, (off == 20, (off != 20) & (off != 12))):
        if c in p: own[c] = np.where(m, other, 0.0)
    ss, r1, r2, age = number(p.SS_VAL), number(p.RESNSS1), number(p.RESNSS2), number(p.A_AGE)
    why = lambda *k: np.isin(r1, k) | np.isin(r2, k); retired, disabled, survivor, child = why(1), why(2), why(3, 5), why(4, 6, 7); none = (ss > 0) & ~retired & ~disabled & ~survivor & ~child
    kinds = (retired | (none & (age >= 62)), (disabled & ~retired) | (none & (age < 62)), survivor & ~retired & ~disabled, child & ~retired & ~disabled & ~survivor)
    for c, m in zip(SOCIAL, kinds):  # the release multiplies each part by one factor to meet its SSA total, so read the factor off the survey half
        if c in p: x = number(p[c]); h = survey & m & (ss > 0) & (x > 0); ratio = float(np.median(x[h] / ss[h])) if h.any() else 1.0; own[c] = np.where(m, ss, 0.0) * ratio; checks[f"{c}, file over answer"] = round(ratio, 4)
    for c, o in own.items():
        x = number(p[c]); m = survey & (o != 0); checks[c] = round(float(np.isclose(x[m], o[m], rtol=.01, atol=1).mean()), 4) if m.any() else None
    return own, checks


def plan(p, who):
    """For each column: the share of what a person holds that leaves them, and the dollars given back. Nothing for anybody but a dependent on a copy."""
    own, checks = reported(p, who); share, back, off = {}, {}, who["off"]; source, wages = p.person_source_id.to_numpy(), ASKED["WSAL_VAL"][0]
    if wages in p: assert not np.isin(source[off], source[~who["copy"] & (number(p.WSAL_VAL) == 0) & (number(p[wages]) != 0)]).any(), "copies of records with no survey answers (ACS): this would take their own income off them"
    for c in AMOUNTS:
        if c not in p or c == FEDERAL: continue
        x, o = number(p[c]), own.get(c, np.zeros(len(p))); o = np.where(np.abs(x - o) <= 1e-3 * np.abs(o), x, o); keep = np.where(x * o > 0, np.sign(x) * np.minimum(np.abs(x), np.abs(o)), 0.0)
        share[c] = np.where(off & (x != 0), 1 - np.divide(keep, x, out=np.zeros(len(p)), where=x != 0), 0.0); back[c] = np.where(off, o - keep, 0.0)
    if FEDERAL in p:  # a part of the public pension, so it leaves in the same proportion
        assert PUBLIC in p, "a federal part and no public pension"; share[FEDERAL], back[FEDERAL] = np.where(off & (number(p[PUBLIC]) == 0), 1.0, share[PUBLIC]), np.zeros(len(p))
    return share, back, checks


def after(c, x, share, back, who, to, factor=1.0):
    """Column c once the amounts leave. x may be in another year's dollars, factor times the file's."""
    x = np.asarray(x, float); go = x * share[c]; out = x - go + back[c] * factor
    if to == "moved" or c in DEDUCTIONS: np.add.at(out, who["head"][go != 0], go[go != 0])
    return out


def flags_after(values, share, who, to):
    """A head who held no income that a qualified-income flag covers takes the flag that most of the arriving dollars had. A head with no
    business income at all takes the service-business flag the same way. A dependent keeps no service-business flag: the build gives them none."""
    out = {}
    if IS_SSTB in values: y = np.asarray(values[IS_SSTB], bool).copy(); y[who["off"]] = False; out[IS_SSTB] = y
    if to != "moved": return out
    amount = {c: np.asarray(values[c], float) for c in FLAGS if c in values}; groups = {f: [c for c in amount if FLAGS[c] == f] for f in FLAG_COLUMNS if f in values}
    if IS_SSTB in values: groups[IS_SSTB] = [*amount]
    for flag, cols in groups.items():
        if not cols: continue
        was, y = np.asarray(values[flag], bool), out.get(flag, np.asarray(values[flag], bool).copy()); go = sum(np.abs(amount[c] * share[c]) for c in cols); r = np.flatnonzero(go); h = who["head"][r]
        free = np.all([amount[c][h] == 0 for c in cols], axis=0); r, h = r[free], h[free]; yes, whole = (np.bincount(h, v, len(y)) for v in (go[r] * was[r], go[r])); got = whole > 0; y[got] = yes[got] * 2 >= whole[got]; out[flag] = y
    return out


def selftest():
    # unit 1 survey, unit 2 its copy (the child listed first), unit 3 a copy whose survey record is gone. The child reported pay of 9
    p = pd.DataFrame(dict(person_id=range(6), person_household_id=[1, 1, 2, 2, 3, 3], person_tax_unit_id=[1, 1, 2, 2, 3, 3], person_source_id=[1, 2, 1, 2, 5, 6], person_support_clone_index=[0, 0, 1, 1, 1, 1],
                          tax_unit_role_input=[b"DEPENDENT", b"HEAD"] * 3, age=[9., 40] * 3))
    for r in RAW + AMOUNTS + UNTAXED: p[r] = 0.0
    for f in FLAG_COLUMNS: p[f] = False
    p["A_AGE"] = p.age; w, gain, loss = "employment_income_before_lsr", "long_term_capital_gains_before_response", "short_term_capital_gains"
    p["WSAL_VAL"] = [9., 50, 9, 50, 9, 50]; p[w] = [9., 50, 4, 60, 30, 70]
    p["INT_VAL"] = [100., 0, 100, 0, 100, 0]; p["taxable_interest_income"] = [68., 0, 68, 0, 200, 0]
    p["DIV_VAL"] = [10., 0, 10, 0, 10, 0]; p["qualified_dividend_income"] = [8., 0, 0, 0, 80, 1]; p["non_qualified_dividend_income"] = [2., 0, 0, 0, 20, 0]
    p["CAP_VAL"] = [10., 0, 10, 0, 0, 0]; p[gain] = [9., 0, 600, 0, 0, 0]; p[loss] = [1., 0, -590, 0, 0, 0]  # a big gain and a big loss that net to what was reported
    p["partnership_income"] = [0., 0, 80, 0, -30, 5]; p["partnership_s_corp_income_would_be_qualified"] = [False, False, True, False, True, False]; p[IS_SSTB] = [False, False, True, False, True, False]
    p["SEMP_VAL"] = [5., 0, 5, 0, 5, 0]; p[SE] = [5., 0, 0, 0, 5, 0]; p[SSTB] = [0., 0, 80, 0, 0, 0]; p["RNT_VAL"] = [-4., 0, -4, 0, 4, 0]; p["rental_income"] = [-4., 0, -10, 0, -6, 1]
    p["tax_exempt_private_pension_income"] = [0., 41, 8.2, 0, 0, 0]; p["taxable_private_pension_income"] = [0., 59, 40, 0, 0, 0]; p[PUBLIC] = [0., 0, 0, 0, 50, 0]; p[FEDERAL] = [0., 0, 0, 0, 30, 0]
    p["DST_SC1"] = [6., 0, 6, 0, 7, 0]; p["DST_VAL1"] = [3., 0, 3, 0, 9, 0]; p["taxable_sep_distributions"] = [3., 0, 13, 0, 8, 0]; p["OI_OFF"] = [20., 0, 20, 0, 12, 0]; p["OI_VAL"] = [7., 0, 7, 0, 7, 0]; p["alimony_income"] = [7., 0, 0, 0, 2, 0]
    p["SS_VAL"] = [6., 0, 6, 0, 0, 0]; p["RESNSS1"] = [3., 0, 3, 0, 0, 0]; p[SOCIAL[2]] = [6., 0, 0, 0, 7, 0]; p[SOCIAL[0]] = [0., 0, 5, 0, 0, 0]; p["home_mortgage_interest"] = [0., 0, 0, 5, 11, 0]
    who = people(p); s, b, checks = plan(p, who); m = {c: after(c, p[c], s, b, who, "moved") for c in s}; d = {c: after(c, p[c], s, b, who, "dropped") for c in s}
    ok = lambda got, want: np.testing.assert_allclose(got, want, atol=1e-9); assert {v for k, v in checks.items() if "over answer" not in k} <= {1.0, None}, checks
    ok(m[w], [9, 50, 9, 60, 9, 91]); ok(d[w], [9, 50, 9, 60, 9, 70])
    ok(m["taxable_interest_income"], [68, 0, 68, 0, 68, 132]); ok(m["partnership_income"], [0, 0, 0, 80, 0, -25]); ok(d["partnership_income"], [0, 0, 0, 0, 0, 5])
    ok(m["qualified_dividend_income"], [8, 0, 8, 0, 8, 73]); ok(m["non_qualified_dividend_income"], [2, 0, 2, 0, 2, 18]); ok(m[gain], [9, 0, 9, 591, 0, 0]); ok(m[loss], [1, 0, 1, -590, 0, 0])
    ok(m[SSTB], [0, 0, 0, 80, 0, 0]); ok(m[SE], [5, 0, 5, 0, 5, 0]); ok(m["rental_income"], [-4, 0, -4, -6, 4, -5]); ok(d["rental_income"], [-4, 0, -4, 0, 4, 1])
    ok(m["taxable_private_pension_income"], [0, 59, 11.8, 28.2, 0, 0]); ok(m[PUBLIC], [0, 0, 0, 0, 0, 50]); ok(m[FEDERAL], [0, 0, 0, 0, 0, 30]); ok(d[FEDERAL], [0] * 6)
    ok(m["taxable_sep_distributions"], [3, 0, 3, 10, 0, 8]); ok(m["alimony_income"], [7, 0, 7, 0, 0, 2]); ok(m["home_mortgage_interest"], [0, 0, 0, 5, 0, 11]); ok(d["home_mortgage_interest"], [0, 0, 0, 5, 0, 11])
    ok(m[SOCIAL[2]], [6, 0, 6, 0, 0, 7]); ok(m[SOCIAL[0]], [0, 0, 0, 5, 0, 0]); ok(d[SOCIAL[0]], [0] * 6)
    q = p.copy(); q[SOCIAL[2]] = [15., 0, 15, 0, 0, 7]; ok(after(SOCIAL[2], q[SOCIAL[2]], *plan(q, who)[:2], who, "dropped"), [15, 0, 15, 0, 0, 7])  # the release multiplied this part by 2.5: the child already holds their own
    q = p.copy(); q["SS_VAL"] = [6., 4, 6, 4, 0, 0]; q["RESNSS1"] = [3., 1, 3, 1, 0, 0]; q[SOCIAL[2]] = [15., 0, 20, 0, 0, 0]; q[SOCIAL[0]] = [0., 5, 0, 5, 3, 0]; t, g, k = plan(q, who)  # each part has its own factor
    ok(after(SOCIAL[2], q[SOCIAL[2]], t, g, who, "moved"), [15, 0, 15, 5, 0, 0]); ok(after(SOCIAL[0], q[SOCIAL[0]], t, g, who, "moved"), [0, 5, 0, 5, 0, 3]); assert k[SOCIAL[0]] == k[SOCIAL[2]] == 1.0, k
    q = p.copy(); q.loc[[0, 2], "WSAL_VAL"] = 0.0; stopped = False
    try: plan(q, who)
    except AssertionError: stopped = True
    assert stopped, "copies of records with no survey answers must stop the run"
    f = flags_after(p, s, who, "moved"); both = "partnership_s_corp_income_would_be_qualified"; assert list(f[both]) == [False, False, True, True, True, False], f  # unit 3's head had some already
    assert list(f[IS_SSTB]) == [False, False, False, True, False, False] and list(flags_after(p, s, who, "dropped")[IS_SSTB]) == [False] * 6
    q = p.copy(); q["s_corp_income"] = [0., 0, 0, 0, 0, 200]; q["partnership_income"] = [0., 0, 0, 0, 30, 0]; q[both] = [False] * 5 + [True]; assert flags_after(q, plan(q, who)[0], who, "moved")[both][5]  # their own S corporation keeps its flag
    q = p.copy(); q["person_tax_unit_id"] = [1, 1, 2, 2, 2, 3]; q["tax_unit_role_input"] = ["DEPENDENT", "HEAD", "DEPENDENT", "HEAD", "DEPENDENT", "HEAD"]; q["partnership_income"] = [0., 0, 10, 0, 1000, 0]; q[both] = [False, False, True, False, False, False]
    z = people(q); assert not flags_after(q, plan(q, z)[0], z, "moved")[both][3]  # most of what arrives isn't qualified
    ok(after(w, 2 * p[w], s, b, who, "moved", 2.0), [18, 100, 18, 120, 18, 182])
    rng = np.random.default_rng(3); order = rng.permutation(6)
    for i in range(300):
        q = p.copy()
        for c in RAW + AMOUNTS + UNTAXED: q[c] = np.where(rng.random(6) < .4, 0, rng.integers(-50, 50, 6)).astype(float)
        for c in [f"DST_SC{k}" for k in SLOTS] + ["RESNSS1", "RESNSS2"]: q[c] = rng.integers(0, 8, 6).astype(float)
        q["OI_OFF"], q["SS_VAL"], q["A_AGE"] = rng.choice([0., 12, 20], 6), np.abs(q.SS_VAL), rng.integers(0, 90, 6)
        for a, cols in ASKED.items():  # the survey half carries fixed fractions of its answers
            for k, c in enumerate(cols): q.loc[:1, c] = q.loc[:1, a] * (0.0 if c == SSTB else [.75, .25][k] if len(cols) > 1 and c != SE else 1.0)
        if i % 2: q = q.iloc[order].reset_index(drop=True).set_index(pd.Index(range(50, 56)))
        who = people(q); s, b, _ = plan(q, who); own, _ = reported(q, who); unit, off, heads = q.person_tax_unit_id.to_numpy(), who["off"], np.isin(np.arange(6), who["head"][who["off"]])
        for c in s:
            x, y, z = q[c].to_numpy(), after(c, q[c], s, b, who, "moved"), after(c, q[c], s, b, who, "dropped"); ok(np.bincount(unit, y), np.bincount(unit, x + b[c])); ok(y[off], z[off]); ok(y[~off & ~heads], x[~off & ~heads])
            if c not in DEDUCTIONS: ok(z[~off], x[~off])
            if c != FEDERAL: ok(z[off], own.get(c, np.zeros(6))[off])  # exactly what they reported
            assert ((s[c] >= 0) & (s[c] <= 1)).all()
    print("selftest ok")


def table(path, out=None):
    import routes_sliced
    with routes_sliced.Sliced(path, "r") as s:
        have = list(s.select("person", start=0, stop=1).columns); cols = [c for c in AMOUNTS if c in have]; flags = [f for f in FLAG_COLUMNS if f in have]
        p = s.select("person", columns=KEYS + RAW + [c for c in UNTAXED if c in have] + cols + flags); h = s.select("household", columns=["household_id", "household_weight"]).set_index("household_id"); w = p.person_household_id.map(h.household_weight).to_numpy(float)
        who = people(p); share, back, checks = plan(p, who); survey, copies = who["dep"] & ~who["copy"], who["dep"] & who["copy"]; b = lambda x, m: float((np.asarray(x, float) * w)[m].sum() / 1e9); every = np.ones(len(p), bool)
        print("not in this file:", [c for c in AMOUNTS if c not in have]); print("share of survey-half reporters whose column equals their own answer, and the Social Security factors:", checks)
        print("dependents, millions: survey", round(w[survey].sum() / 1e6, 2), "copies", round(w[copies].sum() / 1e6, 2))
        rows = []
        for c in cols:
            x = number(p[c]); go = x * share[c]; rows.append(dict(column=c, survey_dependents=b(x, survey), copied_dependents=b(x, copies), leaves=b(go, copies), given_back=b(back[c], copies), after=b(x - go + back[c], copies), leaves_size=b(np.abs(go), copies),
                             records_losing=int((go != 0).sum()), records_given=int((back[c] != 0).sum()), largest_loss=float(np.abs(go * w).max() / 1e9), everybody=b(x, every)))
        t = pd.DataFrame(rows).set_index("column"); pd.set_option("display.width", 240); pd.set_option("display.max_rows", 200); pd.set_option("display.max_columns", 20); print(t.round(3).to_string())
        if IS_SSTB in p: biz = sum(np.abs(number(p[c])) for c in ("partnership_income", "s_corp_income") if c in p); print("partnership and S corporation income (absolute) on copied dependents, $bn:", round(b(biz, copies), 3), "of it with the service-business flag:", round(b(biz, copies & p[IS_SSTB].to_numpy(bool)), 3))
        one = pd.Series({c: float(np.abs(number(p[c]) * w)[copies].max() / 1e9) for c in cols}); print("largest single record among copied dependents, $bn:", one.sort_values(ascending=False).head(6).round(2).to_dict())
        if out: t.round(6).to_csv(out)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    selftest() if sys.argv[1:] == ["--selftest"] else table(*sys.argv[1:3])
