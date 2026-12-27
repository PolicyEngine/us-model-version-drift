"""The Pell Grant by hand: Form 1040 with its printed tax tables, then the worksheets of the Student Aid Index guides
(2024-25, 2025-26, 2026-27, Tables A1 to C6). Shares nothing with the model. Contiguous states."""
import json, os
from fractions import Fraction as F

W = os.path.dirname(os.path.abspath(__file__)) + "/"
TABLE = {y: {int(k): v for k, v in json.load(open(f"{W}table{y}.json")).items()} for y in (2022, 2023, 2024)}
B = {2022: dict(S=[10275, 41775, 89075, 170050], J=[20550, 83550, 178150, 340100], H=[14650, 55900, 89050, 170050]),
     2023: dict(S=[11000, 44725, 95375, 182100], J=[22000, 89450, 190750, 364200], H=[15700, 59850, 95350, 182100]),
     2024: dict(S=[11600, 47150, 100525, 191950], J=[23200, 94300, 201050, 383900], H=[16550, 63100, 100500, 191950])}
RATE = [F(10, 100), F(12, 100), F(22, 100), F(24, 100)]
SD = {2022: dict(S=12950, J=25900, H=19400), 2023: dict(S=13850, J=27700, H=20800), 2024: dict(S=14600, J=29200, H=21900)}
ZERO = {2022: dict(S=41675, J=83350, H=55800), 2023: dict(S=44625, J=89250, H=59750), 2024: dict(S=47025, J=94050, H=63000)}
AMT = {2022: dict(S=75900, J=118100, H=75900), 2023: dict(S=81300, J=126500, H=81300), 2024: dict(S=85700, J=133300, H=85700)}
FPG = {2022: (13590, 4720), 2023: (14580, 5140), 2024: (15060, 5380)}
CAP = {2022: 147000, 2023: 160200, 2024: 168600}
EEA = {2024: 4730, 2025: 4890, 2026: 5000}
IPA_A = {2024: (27600, 34350, 42430, 50060, 58560), 2025: (28530, 35510, 43870, 51750, 60540), 2026: (29190, 36330, 44880, 52950, 61930)}
IPA_B = {2024: (17310, 27750), 2025: (17890, 28690), 2026: (18310, 29350)}
IPA_CM = {2024: (54580, 67400, 79530, 93010), 2025: (56430, 69670, 82220, 96150), 2026: (57730, 71280, 84120, 98370)}
IPA_CU = {2024: (51960, 64700, 79880, 94260), 2025: (53710, 66880, 82570, 97440), 2026: (54950, 68430, 84480, 99700)}
STUDENT = {2024: 11130, 2025: 11510, 2026: 11770}
SAVERS = {2022: (41000, 44000, 68000), 2023: (43500, 47500, 73000), 2024: (46000, 50000, 76500)}
LOWEST = {2024: -1500, 2025: -1826, 2026: -1870}
A5 = {2024: ((20600, 0, 22), (25800, 4532, 25), (31000, 5832, 29), (36300, 7340, 34), (41500, 9142, 40), (None, 11222, 47)),
      2025: ((21300, 0, 22), (26700, 4686, 25), (32000, 6036, 29), (37500, 7573, 34), (42900, 9443, 40), (None, 11603, 47)),
      2026: ((21800, 0, 22), (27300, 4796, 25), (32800, 6171, 29), (38400, 7766, 34), (43900, 9670, 40), (None, 11870, 47))}


def whole(v):
    """Three decimals first, then whole dollars, halves away from zero (guide, page 5)."""
    t = F(int(abs(F(v)) * 1000 + F(1, 2)), 1000)
    r = int(t + F(1, 2))
    return r if v >= 0 else -r


cent = lambda v: F(int(F(v) * 100 + F(1, 2)), 100)


def rates(x, y, s):
    t, lo = F(0), 0
    for r, hi in zip(RATE, B[y][s]):
        t += r * max(F(0), min(F(x), hi) - lo)
        lo = hi
    return t


def printed(x, y, s):
    if x >= 100000:  # Tax Computation Worksheet
        return int(rates(x, y, s) + F(1, 2))
    if x < 25:
        return 0 if x < 5 else 1 if x < 15 else 2
    w = 25 if x < 3000 else 50
    return TABLE[y][int(x // w) * w]["SJMH".index(s)]


def line_16(taxable, ordinary, gain, y, s, r):
    tax = printed(taxable, y, s)
    if gain:  # Qualified Dividends and Capital Gain Tax Worksheet
        free = max(F(0), min(taxable, ZERO[y][s]) - ordinary)
        tax = min(printed(ordinary, y, s) + r(F(15, 100) * (gain - free)), tax)
    return tax


x = lambda h, k: F(str(h.get(k, 0)))


def tax_return(h, ty, mode):
    """Form 1040 in cents or in whole dollars: each line is rounded by itself (2022 instructions, page 23)."""
    r = whole if mode == "dollars" else cent
    s = "J" if h["married"] else "H" if h["deps"] else "S"
    care, w1 = x(h, "care"), x(h, "w1") - x(h, "k1") - x(h, "care")
    limit = min(w1, x(h, "w2") - x(h, "k2")) if h["married"] else w1  # Form 2441, lines 16 to 26
    line_1e = care - min(care, x(h, "bill"), 5000, max(F(0), limit))
    wages, interest, q, se = r(w1 + x(h, "w2") - x(h, "k2")) + r(line_1e), r(x(h, "interest")), r(x(h, "q")), r(x(h, "se"))
    net = r(F(9235, 10000) * se)  # Schedule SE
    setax = F(0) if net < 400 else r(F(124, 1000) * min(net, max(0, CAP[ty] - r(x(h, "w1"))))) + r(F(29, 1000) * net)
    half = r(F(setax) / 2)
    down = r(x(h, "ed")) + r(x(h, "sl")) + r(x(h, "pen"))  # Schedule 1, lines 11, 21 and 18
    agi = wages + interest + q + se - half - down
    schedule_a = r(x(h, "mort")) + r(x(h, "char"))
    taxable = max(F(0), agi - max(SD[ty][s], schedule_a))
    if se:  # Form 8995
        taxable -= min(r(F(20, 100) * (se - half)), r(F(20, 100) * max(F(0), taxable - q)))
    gain = min(q, taxable)
    tax = line_16(taxable, taxable - gain, gain, ty, s, r)
    if h.get("amt"):  # Form 6251, lines 5 to 11
        tax = max(F(tax), r(F(26, 100) * max(0, h["amt"] - AMT[ty][s])))
    credit = sum(2000 if a < 17 else 500 for a in h["deps"])
    saved = [min(2000, r(x(h, "k2")))] + [min(2000, r(x(h, "k1")))] * (h["student"] == "dep")
    if any(saved):  # Form 8880: a full-time student can't take the credit, the student's spouse and a student's parents can
        one, half_, last = SAVERS[ty]
        a = agi / {"J": 1, "H": F(3, 4), "S": F(1, 2)}[s]
        credit += r((F(1, 2) if a <= one else F(1, 5) if a <= half_ else F(1, 10) if a <= last else 0) * sum(saved))
    line22 = max(F(0), tax - credit)
    return dict(agi=agi, taxable=taxable, line22=line22, line24=line22 + setax, setax=setax, earned=wages + se, status=s)


def contribution(a, y):
    if a < 0:
        return max(LOWEST[y], whole(F(22, 100) * a))
    lo = 0
    for top, base, rate in A5[y]:
        if top is None or a <= top:
            return whole(base + F(rate, 100) * (a - lo))
        lo = top


def award(h, y, mode, detail=False):
    ty, t = y - 2, tax_return(h, y - 2, mode)
    agi, tax, earned, m = whole(t["agi"]), whole(t["line24"]), F(t["earned"]), h["married"]
    size = 1 + m + len(h["deps"])
    f = "A" if h["student"] == "dep" else "C" if h["deps"] else "B"
    pay = whole(F(145, 10000) * earned) + whole(F(62, 1000) * min(earned, CAP[ty] * (1 + m)))
    work = min(whole(F(35, 100) * earned), EEA[y])
    if f == "A":
        ipa = IPA_A[y][size - 2]
    elif f == "B":
        ipa, work = IPA_B[y][m], work if m else 0
    else:
        ipa = IPA_CM[y][size - 3] if m else IPA_CU[y][size - 2]
    available = agi - tax - pay - ipa - work
    sai = whole(F(available, 2)) if f == "B" else contribution(available, y)
    if f == "A":
        ws = x(h, "ws")
        own = whole(ws) - whole(x(h, "stax")) - whole(F(145, 10000) * ws) - whole(F(62, 1000) * ws) - STUDENT[y] - max(0, -available)
        sai += max(-1500 if y == 2024 else 0, whole(F(own, 2)))
    sai = max(-1500, sai)
    fpg, single = FPG[ty][0] + FPG[ty][1] * (size - 1), not m
    top = F(225 if single and f != "B" else 175, 100)
    low = F({("A", True): 325, ("A", False): 275, ("C", True): 400, ("C", False): 350}.get((f, single), 275), 100)
    if t["agi"] <= top * fpg:
        a = 7395
    else:
        c = 5 * int(F(7395 - max(sai, 0), 5) + F(1, 2)) if sai < 7395 else 0
        a = c if c >= 740 else 740 if t["agi"] <= low * fpg else 0
        if y >= 2026 and sai >= 14790:
            a = 0
    return dict(t, sai=sai, award=a, available=available, pay=pay) if detail else a


ENTRY = dict(line24="line24", line22="line22", taxable="taxable", agi="agi", setax="setax")


def readings(h, y):
    """The returns, in cents or in whole dollars, that agree with every amount entered from the return."""
    if not h.get("entry"):
        return ["cents", "dollars"]
    filed = tax_return(h, y - 2, h["filed"])
    return [m for m in ("cents", "dollars") if all(tax_return(h, y - 2, m)[k] == filed[k] for k in h["entry"])]
