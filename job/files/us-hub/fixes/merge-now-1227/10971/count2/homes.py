"""Made-up Texas homes for a before-and-after count of tx_tanf, and the hand rule (exact fractions, no model code)."""
import random
from fractions import Fraction as Fr

# C-111 maximum grants by certified size: one parent, two parents. Sizes 2 to 8 and 3 to 8.
# From October of the year named; the October 2026 column is the page's current chart.
GRANT = {
    1: {2017: [250, 289, 347, 386, 444, 482, 548], 2024: [320, 370, 445, 494, 568, 616, 701], 2025: [331, 382, 459, 510, 586, 636, 724], 2026: [336, 388, 466, 517, 595, 646, 735]},
    2: {2017: [192, 317, 356, 413, 453, 508, 547], 2024: [245, 405, 455, 528, 578, 649, 699], 2025: [253, 418, 470, 545, 597, 670, 722], 2026: [257, 425, 477, 553, 606, 680, 733]},
}
NEEDS = {1: [650, 751, 903, 1003, 1153, 1252, 1425], 2: [498, 824, 925, 1073, 1176, 1319, 1422]}
CHART = {1: [163, 188, 226, 251, 288, 313, 356], 2: [125, 206, 231, 268, 294, 330, 356]}


def grant(kind, size, year, month):
    start = year if month >= 10 else year - 1
    start = 2017 if start < 2018 else start   # the model carries its October 2017 amounts back to 2016
    return GRANT[kind][start][size - 2]


def parts(h):
    """Monthly earnings above $120 for each worker, unearned income and care, as fractions."""
    over = [max(Fr(c, 1200) - 120, 0) for c in h["wages"]]
    care = min(Fr(h["care"], 1200), sum(200 if a < 2 else 175 for a in h["kids"]))
    return over, Fr(h["other"], 1200), care


def part_a(h, rule="law"):
    """Form H1101, step 4, Part A: is there unmet need after 1/3 comes off?
    rule 'law': income is at most the whole-dollar chart figure (1 TAC 372.408(a)(2)). 'form': one cent below it (handbook, form).
    'model': below 25 percent of needs and at most the chart figure."""
    over, other, care = parts(h)
    k, n = h["adults"], h["adults"] + len(h["kids"])
    chart, quarter = CHART[k][n - 2], Fr(NEEDS[k][n - 2], 4)
    net = max(sum(o - o / 3 for o in over) - care, 0) + other
    if rule == "at":
        return net in (chart, quarter)
    return {"law": net <= chart, "form": chart - net > 0, "model": net < quarter and net <= chart}[rule]


def law(h, year, view):
    """The year's lawful grants for a family that hasn't had TANF in four months.
    view 'january': applies in January, has the 90 percent deduction for its first four months and then none (A-1425.3).
    view 'monthly': every month as a first month with the deduction. view 'used up': no 90 percent deduction left."""
    over, other, care = parts(h)
    k, n = h["adults"], h["adults"] + len(h["kids"])
    total, on = Fr(0), False
    for m in range(1, 13):
        first = not on or view == "monthly"
        if first:
            ok = NEEDS[k][n - 2] - (max(sum(over) - care, 0) + other) >= Fr(1, 2) and part_a(h)
        else:
            ok = True
        cut = view == "monthly" or (view == "january" and m <= 4)
        rest = sum(o - min(o * Fr(9, 10), 1400) if cut else o for o in over)
        net = max(rest - care, 0) + other
        ok = ok and net <= CHART[k][n - 2]   # 1 TAC 372.408(a)(2)
        if ok:
            total += max(grant(k, n, year, m) - net.numerator // net.denominator, 10)
        on = ok or on
        if on and not ok:
            break   # denied; it counts as a recipient for four more months, and the deduction stays away for a year
    return total


def line(h, rate):
    """Yearly earnings of one worker, in cents, at which income is exactly 25 percent of needs with this rate taken off."""
    _, other, care = parts(dict(h, wages=[]))
    k, n = h["adults"], h["adults"] + len(h["kids"])
    return int((120 + (Fr(NEEDS[k][n - 2], 4) + care - other) / (1 - rate)) * 1200)


THIRD = Fr(1, 3)


def draw(seed=20261228):
    r = random.Random(seed)
    homes = []

    def family():
        adults = 1 if r.random() < 0.6 else 2
        kids = r.choices([1, 2, 3, 4, 5, 6], [35, 30, 18, 10, 5, 2])[0]
        h = {"adults": adults, "kids": [r.randint(0, 16) for _ in range(kids)], "care": 0, "other": 0, "wages": []}
        if r.random() < 0.2:
            h["other"] = r.randint(20, 150) * 1200
        if r.random() < 0.2:
            h["care"] = r.randint(25, 400) * 1200
        h["enrolled"] = r.random() < 0.1
        return h

    for i in range(1500):   # random ones: whole-dollar yearly wages from 0 to twice the limit
        h = family()
        top = line(h, THIRD) // 100 * 2
        h["wages"] = [r.randint(0, top) * 100]
        if h["adults"] == 2:
            h["wages"].append(r.randint(0, top) * 100 if r.random() < 0.3 else 0)
        homes.append(dict(h, set="random"))
    for i in range(600):   # aimed ones: within 1.5 percent below and 1 percent above the limit
        h = family()
        at = line(h, THIRD)
        h["wages"] = [int(at * r.uniform(0.985, 1.01)) // 100 * 100]
        if h["adults"] == 2:
            second = r.randint(1440, max(1441, h["wages"][0] // 200)) * 100 if r.random() < 0.3 else 0
            if second:   # the second worker has a work expense of $120 a month too
                h["wages"][0] = max(h["wages"][0] + 144000 - second, 0)
            h["wages"].append(second)
        homes.append(dict(h, set="aimed"))
    for adults in (1, 2):   # the limits themselves, a cent and a dollar on either side, and the line of 0.33
        for n in range(1, 7):
            h = {"adults": adults, "kids": [5] * n, "care": 0, "other": 0, "enrolled": False, "set": "limits"}
            at, old = line(h, THIRD), line(h, Fr(33, 100))
            for c in (old - 100, old + 100, (old + at) // 200 * 100, at - 100, at - 1, at, at + 1, at + 100):
                homes.append(dict(h, wages=[c] + [0] * (adults - 1)))
            chart = int((120 + CHART[adults][adults + n - 2] / (1 - THIRD)) * 1200)
            if True:   # the limit with the whole-dollar chart figure
                for c in (chart - 100, chart - 1, chart, chart + 1, chart + 100):
                    homes.append(dict(h, wages=[c] + [0] * (adults - 1)))
    for adults, n, other in ((1, 1, 162), (1, 1, 163), (2, 2, 231), (2, 2, 231.1), (2, 3, 268), (1, 5, 288), (2, 1, 205), (2, 1, 206)):   # other income only
        homes.append({"adults": adults, "kids": [5] * n, "care": 0, "other": round(other * 1200), "enrolled": False, "set": "limits", "wages": [0] * adults})
    for c in (512500, 513500, 513600, 514700, 514800, 514900):   # the couple and child of the two partner files
        homes.append({"adults": 2, "kids": [5], "care": 0, "other": 0, "enrolled": False, "set": "partner", "wages": [c, 0]})
    return homes
