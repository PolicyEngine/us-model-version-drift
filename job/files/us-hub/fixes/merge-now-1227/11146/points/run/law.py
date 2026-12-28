"""The forms' rules, written from the forms. Facts taken from the model: income, medical expenses paid, the standard deduction, whether the filer itemizes federally, and the taxes of homes that don't enter them."""
import math

CAP = {2024: 10_000, 2025: 40_000, 2026: 40_400}
VA_LINE_6 = {2024: (323_650, 388_400, 356_000), 2025: (332_700, 399_200, 365_950), 2026: (340_750, 408_900, 374_800)}
IA_LINE_8 = (266_700, 320_000, 293_350)
WHICH = {"SINGLE": 0, "JOINT": 1, "HEAD_OF_HOUSEHOLD": 2}


def cap(year, agi):
    if year < 2018:
        return math.inf
    full = CAP.get(year, 10_000)
    if year >= 2025:
        return max(min(full, 10_000), full - 0.3 * max(0, agi - (500_000 if year == 2025 else 505_000)))
    return full


def gifts(home, year, base):
    share = 0.5 if year == 2017 else 1.0 if year in (2020, 2021) else 0.6
    if year == 2026:
        return min(max(0, home["gifts"] - 0.005 * base), max(0, share * base - 0.005 * base) if home["gifts"] > share * base else home["gifts"])
    return min(home["gifts"], share * base)


def by_law(home, f):
    """Returns the state's amount, or None where a home is outside what this script covers."""
    y, s, agi, std = home["year"], home["state"], f["agi"], f["std"]
    inc, loc, sal, elect, real, personal = f["inc"], f["loc"], f["sal"], home["elect"], home["real"], home["personal"]
    paid = f["paid"]
    sales = elect == "SALES_TAX" or (elect is None and sal > inc + loc)
    a = max(0, sal if sales else inc + loc) if elect else max(sal, inc + loc)
    d = a + real + personal
    e = min(d, cap(y, agi))
    med = max(0, paid - 0.075 * agi)
    other = med + gifts(home, y, agi) + home["mortgage"]
    total = other + e
    if not f["itemizes"] and s != "IA":
        return None
    if y == 2017 and agi > 260_000:
        return None
    state_tax = 0 if sales else max(0, a - loc)
    if s == "VA":
        c = agi + home["add"] - home["sub"]
        limit = VA_LINE_6[y][WHICH[home["status"]]]
        l4, l14 = max(0, paid - 0.10 * max(c, 0)), gifts(home, y, max(c, 0))
        if c <= limit:
            return l4 + (min(a, cap(y, agi)) if sales else 0) + real + personal + home["mortgage"] + l14
        l5a = min(a, cap(y, agi))
        w1 = l4 + l5a + real + personal + home["mortgage"] + l14
        w3 = w1 - l4
        if w3 <= 0:
            return w1
        w9 = min(0.8 * w3, 0.03 * (c - limit))
        w11 = math.floor(w9 / w3 * 1000 + 0.5 + 1e-9) / 1000
        if sales:
            return w1 - w9
        if w1 - l5a <= 0:
            return 0
        return max(0, w1 - w9 - (l5a - l5a * w11))
    if s == "CO":
        x = max(0, e - real - personal) if state_tax + real + personal > e else state_tax
        return min(x, max(0, total - std))
    if s == "MT":
        x = 0 if sales else min(state_tax, max(0, e - loc - real - personal))
        return min(x, max(0, total - std))
    if s == "MO":
        return state_tax if d <= cap(y, agi) else state_tax / d * e
    if s == "MD":
        x = other + (e if sales else min(real + personal, cap(y, agi)))
        return max(0, x - 0.075 * max(0, agi - 200_000)) if y >= 2025 else x
    if s == "OR":
        return other + min(cap(y, agi), real + personal + (0 if sales else loc))
    if s == "UT":
        take = 0 if sales else min(a, 10_000) if y <= 2025 else min(a, max(0, e - real - personal))
        return total - take
    if s == "NE":
        if elect is None:
            sales = not (inc + loc > sal and e > min(cap(y, agi), real + personal + sal))
        return max(0, total - (0 if sales else max(0, inc + loc)))
    if s == "IA":
        l3 = max(0, paid - (0.10 if y <= 2019 else 0.075) * agi)
        l1 = l3 + real + personal + home["mortgage"] + gifts(home, y, agi) + (a if sales and y >= 2018 and f["itemizes"] else 0)
        limit = IA_LINE_8[WHICH[home["status"]]]
        if y != 2018 or agi <= limit:
            return l1
        l2 = state_tax
        l5 = l1 + l2 - l3
        if l5 <= 0:
            return l1
        l11 = min(0.8 * l5, 0.03 * (agi - limit))
        l18 = math.floor((l5 - l11) / l5 * 1000 + 0.5 + 1e-9) / 1000
        return l1 + l2 - l11 - l2 * l18
    if s == "VT":
        l3 = max(0, total - std)
        l4 = 0 if sales else a
        l8 = total - l4 - med - gifts(home, y, agi)
        return min(l3, l4) + max(0, l8 - 2.5 * std)
    return None
