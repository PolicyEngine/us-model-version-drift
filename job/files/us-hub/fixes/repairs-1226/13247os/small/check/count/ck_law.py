"""Florida SNAP in whole cents, written from the manual (2410.0600, 2410.0601, 2610.0410), 7 CFR 273.9 to 273.11 and the published amounts, apart from the model.
Four orders of rounding a member's income of which only a part counts: A the year's twelfth times the share, once. B the month to the cent, then the share to the cent.
C the month, then one person's share to the cent, times the eligible members. D the month less the ineligible members' share, which is rounded."""
from fractions import Fraction as Q

SIZES = {2026: dict(most=(298, 546, 785, 994, 1183, 1421, 1571, 1789), more=218, flat=(209, 209, 209, 223, 261, 299), cap=744, least=24, line=(15650, 5500)),
         2027: dict(most=(306, 562, 808, 1023, 1217, 1463, 1616, 1841), more=225, flat=(217, 217, 217, 229, 268, 308), cap=769, least=25, line=(15960, 5680))}


def near(x):
    """Nearest whole number, a half up."""
    x = Q(x)
    return (2 * x.numerator + x.denominator) // (2 * x.denominator)


def up(x):
    x = Q(x)
    return -(-x.numerator // x.denominator)


def part(year, k, n, order):
    if k == n:
        return near(Q(year, 12))
    if order == "A":
        return near(Q(year * k, 12 * n))
    month = near(Q(year, 12))
    if order == "B":
        return near(Q(month * k, n))
    if order == "C":
        return k * near(Q(month, n))
    return month - near(Q(month * (n - k), n))


def snap(home, month, order="A"):
    """(dollars a month, counted earnings in cents, net income in cents, close to the gross limit)"""
    y = SIZES[2027 if month >= 10 else 2026]
    people = home["people"]
    n, k = len(people), sum(not p["bad"] for p in people)
    earned = unearned = support = 0
    actual = Q(0)
    for p in people:
        have = k if p["bad"] else n
        for source in ("wages", "own"):
            net = p.get(source, 0) - (p.get("costs", 0) if source == "own" else 0)
            earned += part(net, have, n, order)
            actual += Q(net * have, 12 * n)
        for source in ("pension", "alimony"):
            unearned += part(p.get(source, 0), have, n, order)
            actual += Q(p.get(source, 0) * have, 12 * n)
        support += part(p.get("support", 0), have, n, order)
    # Costs divide evenly among the people of the home; each ineligible member's part counts at k/n.
    share = 1 - Q((n - k) * (n - k), n * n)
    def cost(year):
        if order == "A" or k == n:
            return near(Q(year, 12) * share)
        return near(near(Q(year, 12)) * share)
    left = max(earned + unearned - near(Q(earned, 5)) - 100 * y["flat"][min(k, 6) - 1] - cost(home["care"]) - support, 0)
    shelter = min(max(cost(home["rent"]) + 100 * home["allowance"] - near(Q(left, 2)), 0), 100 * y["cap"])
    net = left - shelter if left > shelter else 0
    most = y["most"][min(k, 8) - 1] + max(k - 8, 0) * y["more"]
    pay = most - up(Q(near(Q(3 * net, 10)), 100))
    pay = max(pay, y["least"] if k <= 2 else 0)
    first, more = y["line"]
    limit = Q(200 * (first + more * (k - 1)), 12)
    return (pay if actual <= limit else 0), earned, net, abs(actual - limit) < 300
