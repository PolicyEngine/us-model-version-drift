"""Made-up Arkansas homes and the hand rule for Arkansas's care credit (form AR2441 with the 2013 federal rules). Nothing here imports the model."""
import random
import homes as H

YEARS = [2025, 2026, 2021, 2024]
SHARE, CAP, PLAN = 0.2, 3000, 5000


def rate(agi):
    return max(0.2, 0.35 - 0.01 * H.steps(agi - 15000, 2000))


def lower(earned, students, kids):
    """AR2441 lines 4 and 5: the lower earner; one spouse who studies counts with $3,000 or $6,000."""
    if len(earned) == 1:
        return earned[0]
    floor = (0, 3000, 6000)[min(kids, 2)]
    choices = [min(earned)]
    for i in (0, 1):
        if students[i]:
            choices.append(min(max(earned[i], floor), earned[1 - i]))
    return max(choices)


def credit(h, year):
    """Lines 11 to 30, then lines 3 to 10, from the home's facts; the care bill is the real one, whatever was entered."""
    n, bill = len(h["kids"]), h["care"]
    if not n:
        return 0.0
    net = []
    for a in h["adults"]:
        cash, business = a["wages"] - a["benefits"], a["farm"] + a["partner"]
        base = business * (1 - 0.0765)
        base = base if base >= 400 else 0
        net.append(cash + business - (0.029 * base + 0.124 * min(base, max(0, H.WAGE_BASE[year] - cash))) / 2)
    benefits, students = [a["benefits"] for a in h["adults"]], [a["student"] for a in h["adults"]]
    received = sum(benefits)
    line19 = min(received, bill, lower([max(0, x) for x in net], students, n))
    line24 = max(0, min(line19, PLAN))
    line25 = received - line24
    earned = [max(0, x + (line25 * b / received if received else 0)) for x, b in zip(net, benefits)]
    line30 = max(0, min(CAP * min(n, 2) - line24, bill - line24))
    agi = sum(net) + received - max(0, min(line19, H.PLAN_CAP[year]))
    return SHARE * rate(agi) * min(line30, lower(earned, students, n))


def in_ar(h): return dict(h, state="AR")


def drawn(year):
    r = random.Random(1356290 + year)
    return [in_ar(H.ordinary(r)) for _ in range(700)] + [in_ar(H.low_earner(r)) for _ in range(300)]


def named(year):
    rows = []
    def add(name, adults, kids, care, q): rows.append(in_ar(H.home(name, adults, kids, care, q)))
    A = H.adult
    for w in (5500, 6500, 6750, 7000, 7750, 8000, 9250):
        for kids in ([4], [4, 8]):
            for q in (None, 0.0, 10000.0):
                add(f"60,000 and {w} with 5,000, {len(kids)} child, Q {q}", [A(60000), A(w, 5000)], kids, 10000, q)
    for q in (None, 10000.0):
        add(f"80,000 and 60,000 with 5,000, two children, Q {q}", [A(80000), A(60000, 5000)], [4, 8], 10000, q)
        add(f"80,000 and 60,000 with 5,000, one child, Q {q}", [A(80000), A(60000, 5000)], [4], 10000, q)
        add(f"80,000 with 5,000 and 60,000, two children, Q {q}", [A(80000, 5000), A(60000)], [4, 8], 10000, q)
        add(f"80,000 and 60,000, no benefits, Q {q}", [A(80000), A(60000)], [4, 8], 10000, q)
        add(f"one parent, 30,000 with 2,000, one child, 6,000 of care, Q {q and 6000}", [A(30000, 2000)], [4], 6000, q and 6000)
    for q in (None, 6000.0):
        add(f"one parent, 6,000 with 3,000, two children, 6,000 of care, Q {q}", [A(6000, 3000)], [4, 8], 6000, q)
    for cent in (-0.01, 0, 0.01):
        add(f"limit used up: benefits {3000 + cent:.2f}, one child", [A(80000), A(60000, 3000 + cent)], [4], 10000, 10000.0)
        add(f"$5,000 on line 20: benefits {5000 + cent:.2f}, two children", [A(80000), A(60000, 5000 + cent)], [4, 8], 14000, 14000.0)
        add(f"federal cap: benefits {H.PLAN_CAP[year] + cent:.2f}, two children", [A(80000), A(60000, H.PLAN_CAP[year] + cent)], [4, 8], 14000, 14000.0)
        add(f"care costs {2000 + cent:.2f} against benefits of 2,000", [A(80000), A(60000, 2000)], [4, 8], 2000 + cent, 2000.0 + cent)
        add(f"care costs {6000 + cent:.2f}, benefits 2,000", [A(80000), A(60000, 2000)], [4, 8], 6000 + cent, 6000.0 + cent)
        add(f"earnings and limit meet: {6000 + cent:.2f} with 5,000, two children", [A(60000), A(6000 + cent, 5000)], [4, 8], 10000, 10000.0)
        add(f"income of {15000 + cent:.2f}, one parent, 2,000 of benefits on top", [A(17000 + cent, 2000)], [4], 6000, 6000.0)
    return rows


def reported(year):
    """taxable_dependent_care_benefits_reported entered with the lawful federal amount (a run of its own); half without the expenses."""
    return [in_ar(h) for h in H.reported(year)]


def adjusted(year):
    return [in_ar(h) for h in H.entered_earnings(year)]


def bills(year):
    return [dict(h, by_child=True) for h in drawn(year)[:150] + drawn(year)[700:760]]


GROUPS = {"named": named, "drawn": drawn, "reported": reported, "adjusted": adjusted, "bills": bills}
