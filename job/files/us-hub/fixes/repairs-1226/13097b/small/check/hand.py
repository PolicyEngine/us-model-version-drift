"""Households worked out by hand: (name, year, state, people, variable, person, by law, note). Yearly amounts."""

S = "ssi"
MN = "medicaid_medically_needy_ssi_countable_income_monthly"
OPT = "medicaid_optional_senior_or_disabled_countable_income"
IN = "is_optional_senior_or_disabled_income_eligible"
NH = "nh_ssp_unearned_income_deemed_from_ineligible_parent"


def adult(n, age=44, **k):
    return dict(age=age, person_id=n, **k)


def kid(n, support=None, age=9, p1=1, p2=None, blind=False, student=False, **k):
    d = dict(age=age, person_id=n, parent_1_id=p1, **k)
    if p2:
        d["parent_2_id"] = p2
    if support is not None:
        d["child_support_received"] = support
    if student:
        d["is_full_time_student"] = True
    d["is_blind" if blind else "meets_ssi_disability_criteria"] = True
    return d


def months(first, later, change, year):
    return {f"{year}-{m:02d}": first if m < change else later for m in range(1, 13)}


HAND = []


def case(name, year, state, people, reads, couple=()):
    HAND.append(dict(name=name, year=year, state=state, people=people, reads=reads, couple=list(couple)))


# 1. The payment at home against the support received: equal, three cents a month over, three cents a month under.
for word, got, law in (("equal", 6_000, 6_168.00), ("3 cents a month over", 6_000.36, 6_167.76), ("3 cents a month under", 5_999.64, 6_168.36)):
    case(f"1 student, mother enters $500 a month paid, support {word}", 2026, "KS",
         dict(m=adult(1, child_support_expense=6_000), c=kid(2, got, age=20, p2=9, student=True)), [(S, "c", law)])
# 2. The age limit of 22.
for age, law in ((21, 7_368), (22, 4_968)):
    case(f"2 student aged {age}, absent parent's id entered, $600 a month", 2026, "KS", dict(m=adult(1), c=kid(2, 7_200, age=age, p2=9, student=True)), [(S, "c", law)])
case("2 student who turns 22 in July, $600 a month", 2026, "KS", dict(m=adult(1), c=kid(2, 7_200, age=21, p2=9, student=True, monthly_age=months(21, 22, 7, 2026))), [(S, "c", 6_168)])
case("2 child who turns 18 in July and studies, absent parent's id entered, $600 a month", 2026, "KS",
     dict(m=adult(1), c=kid(2, 7_200, age=17, p2=9, student=True, monthly_age=months(17, 18, 7, 2026))), [(S, "c", 7_368)])
case("2 child who turns 18 in July and studies, one id entered, $600 a month", 2026, "KS",
     dict(m=adult(1), c=kid(2, 7_200, age=17, student=True, monthly_age=months(17, 18, 7, 2026))), [(S, "c", 7_368)])
# 3. Pennsylvania's Medicaid limit of $15,960.
for word, wages, law, inside in (("at the limit", 50_076, 15_960.00, 1), ("1 cent a month over", 50_076.24, 15_960.12, 0), ("1 cent a month under", 50_075.76, 15_959.88, 1)):
    case(f"3 Medicaid in Pennsylvania {word}", 2026, "PA", dict(m=adult(1, employment_income=wages), c=kid(2, 5_400)), [(OPT, "c", law), (IN, "c", inside)])
# 4. Before and after the date from which main's share started.
for year, law in ((2024, 9_156), (2025, 9_444), (2026, 9_768)):
    case(f"4 child with $300 a month of support, {year}", year, "KS", dict(m=adult(1), c=kid(2, 3_600)), [(S, "c", law)])
# 5. States with their own division, and the same family where SSI's applies.
for state in ("HI", "ND", "IL", "NH"):
    case(f"5 two disabled children, {state}", 2026, state, dict(m=adult(1, employment_income=47_820), c=kid(2, 10_800), d=kid(3, age=7)), [(MN, "c", 11_928), (MN, "d", 9_864)])
case("5 two disabled children, Illinois, the parent has $1,200 of dividends", 2026, "IL",
     dict(m=adult(1, employment_income=47_820, qualified_dividend_income=1_200), c=kid(2, 10_800), d=kid(3, age=7)), [(MN, "c", 13_008), (MN, "d", 10_944)])
case("5 two disabled children, Kansas, SSI", 2026, "KS", dict(m=adult(1, employment_income=47_820), c=kid(2, 10_800), d=kid(3, age=7)), [(S, "c", 0), (S, "d", 5_664)])
# 6. Iowa's care at the point where SSI ends.
for word, support, ssi, pay in (("$1,510 a month", 18_120, 88, 3_360), ("$1,521 a month", 18_252, 0, 3_360), ("$1,521.03 a month", 18_252.36, 0, 3_359.76), ("$1,520.97 a month", 18_251.64, .24, 3_360)):
    case(f"6 Iowa, care of $300 a month, support of {word}", 2026, "IA",
         dict(m=adult(1), c=kid(2, support, ia_ssa_category=months("IN_HOME_CARE", "", 13, 2026), ia_ssa_ihhrc_monthly_cost=months(300, 0, 13, 2026))), [(S, "c", ssi), ("ia_ssa", "c", pay)])
# 7. New Hampshire, blind child, the second parent pays $500 out of $300. By the rule's words $5,598.
case("7 New Hampshire, wages of $4,200 and $300, the second pays $500", 2026, "NH",
     dict(m=adult(1, employment_income=50_400), f=adult(2, employment_income=3_600, child_support_expense=6_000), c=kid(3, blind=True, p2=2)), [(NH, "c", 5_598)], ("m", "f"))
# 8. Wages in 2027.
case("8 steady wages of $2,805, pays $120, child gets $240", 2027, "KS", dict(m=adult(1, employment_income=33_660, child_support_expense=1_440), c=kid(2, 2_880)), [(S, "c", 7_416)])
case("8 the same entries: $3,805 to June, $1,805 from July", 2027, "KS", dict(m=adult(1, employment_income=33_660, child_support_expense=1_440), c=kid(2, 2_880)), [(S, "c", 6_042)])
# 9. Must not move.
case("9 student aged 20, one id entered, $600 a month", 2026, "KS", dict(m=adult(1), c=kid(2, 7_200, age=20, student=True)), [(S, "c", 4_968)])
case("9 student aged 20, both parents at home, $600 a month", 2026, "KS", dict(m=adult(1), f=adult(2), c=kid(3, 7_200, age=20, p2=2, student=True)), [(S, "c", 4_968)], ("m", "f"))
case("9 child, parent with wages of $2,500 and no support", 2026, "KS", dict(m=adult(1, employment_income=30_000), c=kid(2)), [(S, "c", 9_606)])
# 10. A child under 18 with both parents at home and $600 a month of support.
case("10 child aged 9, both parents at home, the father enters $600 a month paid", 2026, "KS", dict(m=adult(1), f=adult(2, child_support_expense=7_200), c=kid(3, 7_200, p2=2)), [(S, "c", 4_968)], ("m", "f"))
case("10 child aged 9, mother and stepfather at home, an absent father pays", 2026, "KS", dict(m=adult(1), f=adult(2), c=kid(3, 7_200, p2=2)), [(S, "c", 7_368)], ("m", "f"))
case("10 the same entries, but the father at home pays", 2026, "KS", dict(m=adult(1), f=adult(2), c=kid(3, 7_200, p2=2)), [(S, "c", 4_968)], ("m", "f"))
# 11. A child who turns 18 in July, $300 a month of support, absent parent's id entered. The model takes a 17-year-old for a pupil unless the entry says no.
case("11 turns 18 in July, entered as no student", 2026, "KS", dict(m=adult(1), c=kid(2, 3_600, age=17, p2=9, monthly_age=months(17, 18, 7, 2026), is_full_time_student=False)), [(S, "c", 9_168)])
case("11 turns 18 in July, no entry on school", 2026, "KS", dict(m=adult(1), c=kid(2, 3_600, age=17, p2=9, monthly_age=months(17, 18, 7, 2026))), [(S, "c", 9_768)])
