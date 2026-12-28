"""Vermont child care aid (CCFAP) by hand, month by month, from the facts of a home. Written from CCFAP Regulations I B 22 and II B 2 (items 7 and 11), CDD.1110 D
(February 2, 2026), 33 V.S.A. 3512(a), the income guidelines of October 2024 and the capped state rates of June 30, 2024 and July 13, 2025. Nothing here reads the model.

Assumptions: the poverty guideline of the year holds for the whole year; a rate that changes in the middle of a month counts from the next month; income comes evenly;
an adult works, so the service need is met; support comes off in every month in which it is paid, with the manual's factors also before February 2026.
"""

from fractions import Fraction as F

GUIDELINE = {2025: (15650, 5500), 2026: (15960, 5680)}
# under 2, 2, 3 to 5, 6 and older; until July 2025 and from August 2025
RATES = {
    ("center", "full"): ((471, 443, 439, 371), (495, 465, 439, 371)),
    ("center", "part"): ((258, 243, 240, 204), (271, 255, 240, 204)),
    ("home", "full"): ((387, 364, 361, 321), (407, 382, 361, 321)),
    ("home", "part"): ((212, 200, 198, 176), (223, 210, 198, 176)),
}
FACTOR = {"weekly": F(43, 10), "biweekly": F(215, 100), "semimonthly": F(2), "monthly": F(1), "verified": F(1)}


def weekly_share(income, guideline):
    """$0 up to 175 percent, then $50, and $25 more for every 25 points; the limit is 575 percent."""
    if income <= guideline * F(175, 100):
        return 0
    if income > guideline * F(575, 100):
        return None
    steps = (income / guideline - F(175, 100)) / F(25, 100)
    whole = steps.numerator // steps.denominator
    return 50 + 25 * (whole if steps != whole else whole - 1)


def support_month(s):
    if s["how"] == "history":
        return F(str(s["amount"])) / s["months"]
    return F(str(s["amount"])) * FACTOR[s["how"]]


def year_amount(home):
    """members: age, earned, other, caretaker; support: what caretakers pay to other households; care: age, provider, hours."""
    first, more = GUIDELINE[home["year"]]
    members, total = home["members"], F(0)
    guideline = F(first + more * (len(members) - 1))
    income = sum((F(str(m["other"])) + (F(str(m["earned"])) if m["age"] >= 18 or m["caretaker"] else 0) for m in members), F(0))
    income -= 12 * sum((support_month(s) for s in home["support"] if s["caretaker"]), F(0))
    share = weekly_share(max(income, F(0)), guideline)
    for month in range(1, 13):
        late = home["year"] > 2025 or month > 7
        if share is None:
            continue
        rates = sum(RATES[c["provider"], c["hours"]][late][0 if c["age"] < 2 else 1 if c["age"] < 3 else 2 if c["age"] < 6 else 3] for c in home["care"])
        total += max(rates - share, 0) * F(52, 12)
    return round(float(total), 2)
