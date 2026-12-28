"""Pennsylvania Medicaid for older people, by hand from the rules. Nothing here reads the model.

Amounts a month. SSI: 967 and 1,450 (2025), 994 and 1,491 (2026). Supplement: personal care 639.30 and 1,357.40, domiciliary care 634.30 and 1,347.40, at home 22.10 and 33.30.
Healthy Horizons: 100% of the poverty guideline, a month's limit rounded up to a dollar. Medically needy: 425 and 442; savings up to 2,400 and 3,200. SSI and Healthy Horizons: savings up to 2,000 and 3,000.
A couple counts as a couple up to and with the month in which a care home splits it (POMS SI 01415.058 K.2.b; SI PHI01415.010 Appendix I note 2; 42 CFR 435.602(a)(2)(iii)); two spouses in domiciliary care stay a couple.
"""

FBR = {2025: (967.0, 1450.0), 2026: (994.0, 1491.0)}
SUPPLEMENT = {"PC": (639.30, 1357.40), "DC": (634.30, 1347.40), "home": (22.10, 33.30)}
HORIZONS = {2025: (1305.0, 1763.0), 2026: (1330.0, 1804.0)}  # 15,650 and 21,150; 15,960 and 21,640
NEEDY = (425.0, 442.0)
PREMIUM = {2025: 185.00, 2026: 202.90}
PREMIUM_HELP = {2025: (1761.0, 2380.0), 2026: (1796.0, 2435.0)}  # 135% of the guideline
ADULT = {2025: 21150 * 1.38 / 12, 2026: 21640 * 1.38 / 12}


def countable(unearned, earned):
    left = max(20 - unearned, 0)
    return round(max(unearned - 20, 0) + max(earned - 65 - left, 0) / 2, 4)


def alone(p, other, year, place):
    c = countable(p["unearned"], p["wage"])
    single, gross = FBR[year][0], p["unearned"] + p["wage"]
    if p["savings"] <= 2000:
        if c < single or (c < round(single + SUPPLEMENT[place][0], 2) and gross <= 3 * single):
            return True
        if c <= HORIZONS[year][0]:
            return True
    costs = p["costs"] + (other["costs"] if other and p["owes_other"] else 0)
    costs += PREMIUM[year] if c >= PREMIUM_HELP[year][0] else 0
    return p["savings"] <= 2400 and round(c - costs, 4) <= NEEDY[0]


def together(p, other, year, place):
    total = countable(p["unearned"] + other["unearned"], p["wage"] + other["wage"])
    savings, single, couple = p["savings"] + other["savings"], *FBR[year]
    if savings <= 3000:
        if total < couple:
            return True
        if total / 2 < couple / 2 + SUPPLEMENT[place][1] / 2 and p["unearned"] + p["wage"] <= 3 * single:
            return True
        if total <= HORIZONS[year][1]:
            return True
    costs = p["costs"] + other["costs"] + (2 * PREMIUM[year] if total >= PREMIUM_HELP[year][1] else 0)
    return savings <= 3200 and round(total - costs, 4) <= NEEDY[1]


def year_answer(people, places, year):
    """people: one or two dicts (unearned, wage, savings, costs, owes_other, older). places: for each, 13 places, December before and the twelve months."""
    out = []
    for i, p in enumerate(people):
        other = people[1 - i] if len(people) == 2 else None
        if not p["older"]:  # under 65 without Medicare: the adult group, on both spouses' whole income
            out.append(sum(q["unearned"] + q["wage"] for q in people) <= ADULT[year])
            continue
        # a spouse under 65 who isn't disabled is no member of an SSI couple; such homes are drawn only with a split that is older than the year
        def split(m):
            a, b = places[0][m], places[1][m]
            return "PC" in (a, b) or (a == "DC") != (b == "DC")
        yes = False
        for m in range(1, 13):
            place = places[i][m]
            if other is None or (split(m) and split(m - 1)):
                yes |= alone(p, other, year, place)
            else:
                assert other["older"]
                yes |= together(p, other, year, place)
        out.append(bool(yes))
    return out
