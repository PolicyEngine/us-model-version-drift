"""Extra homes by hand for check 3. Each: name, prog, year, home, lawful amounts by hand. a = the parent."""


def home(people, tax, spm=None, marital=None, house=None, spm_in=None):
    who = list(people)
    spm = spm or [who]
    g = dict(tax_units=[({"filing_status": s} if s else {}, list(m)) for m, s in tax], spm_units=[(dict((spm_in or {}).get(i, {})), list(m)) for i, m in enumerate(spm)],
             families=[({}, who)], households=[(dict(house), who)])
    if marital != "omit":
        g["marital_units"] = [({}, list(m)) for m in (marital or who)]
    return dict(people=people, groups=g)


def P(age, wage=None, **k):
    d = dict(age=age, **k)
    if wage:
        d["employment_income"] = wage
    return d


def ids(d, n, p1=0, p2=0):
    d["person_id"] = n
    if p1:
        d["parent_1_id"] = p1
    if p2:
        d["parent_2_id"] = p2
    return d


def extras():
    out = []

    def add(name, prog, year, h, law, omit=0):
        out.append(dict(id=f"X-{len(out)}", prog=prog, year=year, fam="X " + name, age=0, inc="", form=dict(x=1), ref=name, isref=0, law=law, site=0, omit=omit, home=h, drop=0, extra=1))

    # ---------- Louisiana: b's own child or stepchild, and a grown son of the mother
    LA = {"state_code": "LA"}
    care = dict(childcare_hours_per_week=40, pre_subsidy_childcare_expenses=15_600)
    for wb, law in ((0, 8_316.0), (60_000, 8_316.0), (30_000, 8_316.0)):
        W = dict(weekly_hours_worked_before_lsr=40)
        for mu in ("apart", "omit"):
            m = "omit" if mu == "omit" else None
            o = int(mu == "omit")
            mother = lambda n=1, age=25: ids(P(age, 24_000, own_children_in_household=n, **W), 1)
            second = lambda age, n, **k: ids(P(age, wb, own_children_in_household=n, **(W if wb else {}), **k), 2)
            c = lambda: ids(P(4, **care), 3, 1, 5)
            add(f"LA uncle 30 with a stepchild whose ids name two absent parents, {wb}, {mu}", "LA", 2026, home(dict(a=mother(), b=second(30, 1), c=c(), d=ids(P(6), 4, 6, 7)), [("ac", 0), ("bd", 0)], None, m, LA), dict(la_ccap=law), o)
            add(f"LA uncle 30 with his own child by ids, {wb}, {mu}", "LA", 2026, home(dict(a=mother(), b=second(30, 1), c=c(), d=ids(P(6), 4, 2, 7)), [("ac", 0), ("bd", 0)], None, m, LA), dict(la_ccap=law), o)
            add(f"LA mother 40 with a son of 19 (count 2), uncle 30 with his child (count 1), {wb}, {mu}", "LA", 2026, home(dict(a=mother(2, 40), b=second(30, 1), c=c(), d=ids(P(6), 4), e=ids(P(19), 8)), [("ace", 0), ("bd", 0)], None, m, LA), dict(la_ccap=law), o)
            # the husband in a larger home: stepfather, with the grandmother of the child there too
            if wb != 30_000:
                add(f"LA stepfather 30 (count 1) and the mother's own mother of 50 by ids, {wb}, {mu}", "LA", 2026, home(dict(a=ids(P(25, 24_000, own_children_in_household=1, **W), 1, 8, 9), b=second(30, 1), c=c(), e=ids(P(50), 8)), [("ac", 0), ("b", 0), ("e", 0)], None, m, LA), dict(la_ccap=0.0), o)
                add(f"LA stepfather 30 with two stepchildren (count 2), {wb}, {mu}", "LA", 2026, home(dict(a=mother(2), b=second(30, 2), c=c(), d=ids(P(6), 4, 1, 5)), [("acd", 0), ("b", 0)], None, m, LA), dict(la_ccap=0.0) if wb == 0 else {}, o)
    # ---------- California: units omitted, one return, mother 25 with a child of 8 or 13
    CA = {"state_code": "CA", "county": "LOS_ANGELES_COUNTY_CA"}
    stu = dict(is_full_time_college_student=True)
    for tag, wa, age_c, extra_b, law in (("35,232", 35_232, 8, {}, dict(ca_tanf=0.0)), ("35,232 and a student", 35_232, 13, stu, dict(ca_tanf=0.0, snap=291.0)), ("no pay", 0, 8, {}, dict(ca_tanf=11_211.0))):
        for name, a_ids, b_ids, more in (("sisters by ids", (8, 7), (8, 7), {}), ("half sisters by one id", (8, 7), (8, 6), {}), ("stepmother of 35 named as the mother's parent", (7, 2), (0, 0), {}),
                                         ("a friend entered as unrelated", (0, 0), (0, 0), dict(is_related_to_head_or_spouse=False)), ("unmarried partner", (0, 0), (0, 0), dict(is_unmarried_partner_of_household_head=True))):
            p = dict(a=ids(P(25, wa), 1, *a_ids), b=ids(P(35 if "35" in name else 30, **extra_b, **more), 2, *b_ids), c=ids(P(age_c), 3, 1, 5))
            if "partner" in name:
                p["a"]["is_household_head"] = True
            add(f"CA {name}, {tag}", "CA", 2026, home(p, [("abc", 0)], None, "omit", CA, {0: dict(is_tanf_enrolled=True)}), law, 1)
    p = dict(a=ids(P(30, 52_000), 1, 8, 7), b=ids(P(28, **stu), 2, 8, 7), c=ids(P(13), 3, 1, 5), d=ids(P(14), 4, 1, 5), e=ids(P(15), 9, 1, 5))
    add("CA sisters by ids, three children, 52,000 and a student", "CA", 2026, home(p, [("abcde", 0)], None, "omit", CA, {0: dict(is_tanf_enrolled=True)}), {}, 1)
    # ---------- Indiana 2026: the second unit pays bills too
    IN = {"state_code": "IN"}
    bills = dict(heating_type="NATURAL_GAS", heating_expense=1_200, pre_subsidy_electricity_expense=900)
    more = dict(heating_type="NATURAL_GAS", heating_expense=1_500, pre_subsidy_electricity_expense=1_000)
    top = 107_554
    add("IN mother and child, roommate of 45 with 14,000, both units pay bills", "IN", 2026, home(dict(a=P(25, 20_000), b=P(45, 14_000), c=P(9)), [("ac", 0), ("b", 0)], ["ac", "b"], None, IN, {0: bills, 1: more}), dict(in_eap_home=float((5 + 4) * 25 + 100)))
    add("IN mother and child, her daughter of 19 with 30,000 on the mother's return, count 2, own unit", "IN", 2026, home(dict(a=P(45, 20_000, own_children_in_household=2), b=P(19, 30_000, is_tax_unit_dependent=True), c=P(9)), [("abc", 0)], ["ac", "b"], None, IN, {0: bills}), dict(in_eap_home=float((2 + 4) * 25 + 50)))
    add("IN mother and child, grandmother of 70 with 12,000 of Social Security in her own unit", "IN", 2026, home(dict(a=P(40, 20_000), b=P(70, social_security_retirement=12_000), c=P(9)), [("ac", 0), ("b", 0)], ["ac", "b"], None, IN, {0: bills}), {})
    # ---------- FCC 2025: the ratio over 15,650 + 5,500 for each further person
    for name, b, c, extra in (("father as a dependent with a loss of 5,000 and pay of 4,000", P(45, 4_000, self_employment_income=-5_000, is_tax_unit_dependent=True), P(17), 4_000), ("child of 17 with survivor's benefits of 12,000 and pay of 3,000", P(45, 0), P(17, 3_000, social_security_survivors=12_000), 3_000),
                              ("grandmother and child of 17, both with a count, units apart, pay 4,000 and 3,000", P(62, 4_000, own_children_in_household=1), P(17, 3_000), 7_000)):
        ratio = round((31_000 + extra) / 26_650, 6)
        add("FCC " + name, "FCC", 2025, home(dict(a=P(40, 31_000, own_children_in_household=1), b=b, c=c), [("abc", 0)], None, None, {"state_code": "WY"}, {0: dict(phone_cost=600, broadband_cost=600)}), dict(fcc_fpg_ratio=ratio, is_lifeline_income_eligible=float(ratio <= 1.35)))
    # ---------- WIC 2026: two mothers, two infants
    F = dict(is_female=True)
    add("WIC sisters on one return, a foster infant and b's own infant, b gave birth", "WIC", 2026, home(dict(a=P(25, 12_000, own_children_in_household=1, **F), b=P(30, 6_000, own_children_in_household=1, under_60_days_postpartum=True, **F), c=P(0.1, is_female=False, is_in_foster_care=True), d=P(3, is_female=False), e=P(0.1, is_female=False)), [("abcde", 0)], None, None, {"state_code": "GA"}), dict(wic_category_a="NONE", wic_category_b="POSTPARTUM"))
    add("WIC grandmother of 45 (count 1), her daughter of 25 (count 1) who gave birth, foster infant, units apart", "WIC", 2026, home(dict(a=P(25, 12_000, own_children_in_household=1, under_60_days_postpartum=True, **F), b=P(45, 6_000, own_children_in_household=1, **F), c=P(0.1, is_female=False, is_in_foster_care=True), d=P(3, is_female=False)), [("abcd", 0)], None, None, {"state_code": "GA"}), dict(wic_category_a="POSTPARTUM", wic_category_b="NONE"))
    # ---------- New Mexico 2025: the near miss with and without an entered AGI, and a teen couple on the grandmother's return
    gains = lambda w, g: dict(employment_income=w, long_term_capital_gains=g)
    for agi in (0, 1):
        for st in (0, 1):
            h = home(dict(a=dict(age=17, **gains(70_000, 10_000)), b=dict(age=19, **gains(8_000, 3_000)), c=P(1)), [("ac", "SEPARATE" if st else 0), ("b", "SEPARATE" if st else 0)], None, ["ab", "c"], {"state_code": "NM"})
            if agi:
                h["groups"]["tax_units"][0][0]["adjusted_gross_income"], h["groups"]["tax_units"][1][0]["adjusted_gross_income"] = 80_000, 11_000
            add(f"NM couple 17 and 19 on two returns, status {'entered' if st else 'left out'}, AGI {'entered' if agi else 'left out'}", "NM", 2025, h, dict(nm_income_tax_home=2_492.5, nm_net_capital_gains_deduction_home=2_500.0))
    for age in (17, 19):
        add(f"NM grandmother of 45 with 40,000, her child of {age} with 5,000 in gains and the spouse of {age} on her return", "NM", 2025, home(dict(a=dict(age=45, employment_income=40_000, own_children_in_household=1), b=dict(age=age, is_tax_unit_dependent=True, **gains(3_000, 5_000)), e=dict(age=age, is_tax_unit_dependent=True), c=P(1)), [("abec", 0)], None, ["a", "be", "c"], {"state_code": "NM"}), {})
    return out
