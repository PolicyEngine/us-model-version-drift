"""Oklahoma's supplement and SSI for a disabled child (or a disabled adult with a working spouse), worked out from the rule's text with exact fractions. Doesn't import the model.
20 CFR 416.1163, 416.1165, 416.1161(a)(10); OAC 317:35-5-42 (i), (l), (m), (n); OAC 340:15-1-6; Appendix C-1 of 7/1/2026.
2025: federal rates of 2025; the supplement's $40 is the model's amount for that year (the 2025 edition of the appendix wasn't opened), and no home of 2025 has a sibling."""
from fractions import Fraction as F
import math

RATES = {2025: (F(967), F(1450)), 2026: (F(994), F(1491))}
TOP, ALLOC, WITH_SPOUSE = F(40), F(498), F(1532)
q = lambda x: F(str(x))
whole = lambda x: F(math.floor(x + F(1, 2))) if x >= 0 else x


def countable(earned, unearned):
    general = min(F(20), max(unearned, 0))
    return max(unearned, 0) - general + max(earned - 65 - (20 - general), 0) / 2


def pool(people, month, state):
    """Earned and unearned income of the parents (or the spouse) in a month, after support."""
    earned = unearned = F(0)
    for p in people:
        wages, prem, own = q(p.get("wages", 0)) / 12, q(p.get("premiums", 0)) / 12, q(p.get("self", 0)) / 12
        if "by_month" in p:
            wages = q(p["by_month"][month])
        other = [q(x) / 12 for x in p.get("other", ())]
        if "other_by_month" in p:
            other = [q(p["other_by_month"][month])]
        if state:
            e, u = whole(wages) + whole(own), sum((whole(x) for x in other), F(0))
        else:
            e, u = wages - min(wages, prem) + own, sum(other, F(0))
        support = q(p.get("support", 0)) / 12
        first = min(support, max(u, 0))
        u -= first
        e -= min(support - first, max(e, 0))
        earned, unearned = earned + e, unearned + u
    return earned, unearned


def month_of(f, year, month):
    one, two = RATES[year]
    kids = f.get("siblings", 0) - (f.get("on_tanf", 0) if month + 1 in f.get("tanf_months", range(1, 13)) else 0)
    if f["who"] == "none":
        return F(0), F(0)
    if f["who"] == "alone":                       # a disabled person without anybody whose income counts
        return one, TOP
    e, u = pool(f["people"], month, False)
    se, su = pool(f["people"], month, True)
    if f["who"] == "adult":
        base, allow = two - one, F(0)
        left = e + u - base * kids
        cut = min(base * kids, max(u, 0))
        pair = countable(max(e - (base * kids - cut), 0), u - cut)
        ssi = one if left <= base else min(one, max(two - pair, 0))
        cut = min(ALLOC * kids, max(su, 0))
        gap = WITH_SPOUSE - countable(max(se - (ALLOC * kids - cut), 0), su - cut) - ssi
        return ssi, min(max(gap, 0), TOP)
    n = f.get("disabled", 1)
    rate = two if len(f["people"]) == 2 else one

    def deemed(e, u, per_child):
        off = per_child * kids
        rest = max(off - max(u, 0), 0) if u >= 0 else off
        return max(countable(max(e - rest, 0), max(u - off, 0)) - rate, 0) / n

    ssi = max(one - max(deemed(e, u, two - one) - 20, 0), 0)
    own = max(deemed(se, su, ALLOC) - 20, 0) + ssi
    return n * ssi, n * min(max(one + TOP - own, 0), TOP)


def law(home):
    months = [month_of(home["facts"], home["year"], m) for m in range(12)]
    ssi, more = sum(m[0] for m in months), sum(m[1] for m in months)
    if "granny" in home["people"]:                # aged, single, her own Social Security counts only for herself
        one, own = RATES[home["year"]][0], q(home["people"]["granny"]["social_security_retirement"]) / 12
        hers = max(one - max(own - 20, 0), 0)
        ssi, more = ssi + 12 * hers, more + 12 * min(max(one + TOP - max(whole(own) - 20, 0) - hers, 0), TOP)
    return float(ssi), float(more)
