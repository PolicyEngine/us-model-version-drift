"""California income tax after credits by hand, 2025 and 2026, for homes whose only income is wages. Imports no model code.

2025: Form 540 and its booklet, Schedule CA line 29, Schedule P, FTB 3514 booklet. 2026: the 2026 tax rate schedules, standard deduction, exemption credits and CalEITC amounts;
the minimum tax amounts and the young child and foster youth credits of 2026 aren't in this file as printed amounts, so they are 2025's times 1.034."""
import math

RATE = (0.01, 0.02, 0.04, 0.06, 0.08, 0.093, 0.103, 0.113, 0.123)
SCHEDULE_X = {2025: (11079, 26264, 41452, 57542, 72724, 371479, 445771, 742953), 2026: (11456, 27157, 42861, 59498, 75197, 384109, 460927, 768213)}
SCHEDULE_Z = {2025: (22173, 52530, 67716, 83805, 98990, 505208, 606251, 1010417), 2026: (22927, 54316, 70018, 86654, 102356, 522385, 626864, 1044771)}
STANDARD, ADULT, CHILD = {2025: 5706, 2026: 5900}, {2025: 153, 2026: 158}, {2025: 475, 2026: 491}
INCOME_LIMIT = {2025: dict(S=252203, M=252203, H=378310, J=504411), 2026: dict(S=260778, M=260778, H=391173, J=521561)}
RENT_LIMIT = {2025: 53994, 2026: 55830}
scaled = lambda y, a: a if y == 2025 else round(a * 1.034)
MINIMUM = dict(S=(92749, 347808), M=(61830, 231868), H=(92749, 347808), J=(123667, 463745))   # exemption, where it starts to fall
# CalEITC, R&TC 17052(b) and (o): earned income amount, then for the final phase-out the starting credit and the earned income amount
TOP = {2025: (4661, 6998, 9823, 9823), 2026: (4819, 7236, 10157, 10157)}
LAST_CREDIT = {2025: (252, 636, 636, 636), 2026: (261, 658, 658, 658)}
LAST_START = {2025: (5451, 11798, 17779, 17987), 2026: (5636, 12199, 18383, 18599)}
IN, SHARE, OUT = (0.0765, 0.34, 0.40, 0.45), (0.0545, 0.0633, 0.0420, 0.0415), (0.0108, 0.0354, 0.0494, 0.0501)
END = {2025: 32901, 2026: 34051}


def caleitc(y, wages, children):
    n = min(children, 3)
    if wages <= 0 or wages >= END[y]: return 0.0
    first = 0.85 * IN[n] * max(0, min(wages, TOP[y][n]) - max(0, wages - TOP[y][n]))
    if first <= LAST_CREDIT[y][n] and wages >= LAST_START[y][n]:
        return max(1.0, 0.85 * (SHARE[n] * LAST_START[y][n] - OUT[n] * (wages - LAST_START[y][n])))
    return first


def law(y, status, wages, ages=(), seniors=0, property_tax=0, renter=0, partner=None, adjustment=0, apart=True, foster=0):
    """status: S single, M separate, H head of household, J joint, as the California return has it. ages: the children's. partner: "I" or "S" binds the deduction, None leaves the larger one.
    renter: the renter's credit within the limit. adjustment: line 13 less federal income. apart: whether the partners lived apart, for a separate return. foster: former foster youth of 18 to 25."""
    income = wages + adjustment; two = 2 if status in "JH" else 1
    over = max(0, income - INCOME_LIMIT[y][status])
    itemized = property_tax - min(0.8 * property_tax, 0.06 * over); standard = STANDARD[y] * two
    itemizes = partner == "I" or partner is None and itemized > standard
    taxable = max(0, income - (itemized if itemizes else standard))
    edges = SCHEDULE_Z[y] if status == "H" else [e * (2 if status == "J" else 1) for e in SCHEDULE_X[y]]
    regular = sum(r * max(0, min(taxable, b) - a) for r, a, b in zip(RATE, (0, *edges), (*edges, math.inf)))
    # Schedule P: the property tax goes back in, for an itemizer without the part that the limit took off; the standard deduction goes back in as well
    base = income; full, start = (scaled(y, a) for a in MINIMUM[status])
    if status == "M" and base > scaled(y, 479188): base += min(0.25 * (base - scaled(y, 479188)), full)
    minimum = max(0, 0.07 * max(0, base - max(0, full - 0.25 * max(0, base - start))) - regular)
    steps = math.ceil(over / (1250 if status == "M" else 2500))
    credits = ((2 if status == "J" else 1) + seniors) * max(0, ADULT[y] - 6 * steps) + len(ages) * max(0, CHILD[y] - 6 * steps)
    if income <= RENT_LIMIT[y] * two: credits += renter
    allowed = status != "M" or len(ages) > 0 and apart   # FTB 3514, Step 4, question d
    earned = caleitc(y, wages, len(ages)) if allowed else 0
    cut = scaled(y, 1189), scaled(y, 27425)
    each = max(0, cut[0] - 0.2171 * max(0, wages - cut[1])) if allowed and (earned > 0 or wages <= 0) else 0
    young = each if any(a < 6 for a in ages) else 0
    return max(0, regular - credits) + minimum - earned - young - foster * (each if earned > 0 else 0)
