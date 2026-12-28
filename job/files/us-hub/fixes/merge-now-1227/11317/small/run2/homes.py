"""Made-up homes and a hand rule for the premium tax credit's own share. Doesn't import the model. Money in whole cents, rates as fractions."""
import random
from fractions import Fraction as Q

# Poverty guideline of the year before the coverage year: first person, each further person (HHS; 2016 has a table).
GUIDE = {
    "C": {2014: (11490, 4020), 2015: (11670, 4060), 2018: (12060, 4180), 2020: (12490, 4420), 2025: (15060, 5380), 2026: (15650, 5500), 2027: (15960, 5680)},
    "AK": {2014: (14350, 5030), 2015: (14580, 5080), 2018: (15060, 5230), 2020: (15600, 5530), 2025: (18810, 6730), 2026: (19550, 6880), 2027: (19950, 7100)},
    "HI": {2014: (13230, 4620), 2015: (13420, 4670), 2018: (13860, 4810), 2020: (14380, 5080), 2025: (17310, 6190), 2026: (17990, 6330), 2027: (18360, 6530)},
}
# Form 8962 Table 2 / revenue procedures, in hundredths of a percent: below 133, at 133, at 150, 200, 250, 300 percent.
RATES = {2014: (200, 300, 400, 630, 805, 950), 2015: (201, 302, 402, 634, 810, 956), 2018: (201, 302, 403, 634, 810, 956), 2020: (206, 309, 412, 649, 829, 978), 2026: (210, 314, 419, 660, 844, 996), 2027: (215, 323, 430, 678, 866, 1022)}
OFFER = {2025: 902, 2026: 996, 2027: 1022}


def line4(year, state, size):
    first, more = GUIDE.get(state, GUIDE["C"])[year]
    return first + more * (size - 1)


def line5(year, state, size, cents):
    """Percent of the poverty line, rounded as the form of that year says; cents and a guideline in whole dollars."""
    g = line4(year, state, size)          # cents / g is the percentage
    if year == 2014:
        if 100 * g <= cents <= 399 * g: return (2 * cents + g) // (2 * g)
        if cents > 400 * g: return min(-(-cents // g), 999)
    return cents // g


def rate(year, pc):
    if year == 2025: steps, low, high = (0, 150, 200, 250, 300, 400), (0, 0, 200, 400, 600, 850), (0, 200, 400, 600, 850, 850)
    else:
        a = RATES[year]; steps, low, high = (0, 133, 150, 200, 250, 300), a, (a[0], a[2], a[3], a[4], a[5], a[5])
    i = max(j for j, s in enumerate(steps) if pc >= s)
    v = Q(low[i]) if i == 5 else Q(low[i]) + Q(pc - steps[i], steps[i + 1] - steps[i]) * (high[i] - low[i])
    return Q(int(v + Q(1, 2)), 10000)


def law(h):
    year, size, cents = h["year"], h["size"], sum(h["wages"])
    g = line4(year, h["state"], size); pc = line5(year, h["state"], size, cents)
    share = Q(cents, 100) * rate(year, min(pc, 400))
    ok = cents >= 100 * g and (year == 2025 or cents <= 400 * g)
    barred = False
    if h.get("offer") is not None: barred = h["offer"] * 10000 <= cents * OFFER[year]      # "does not exceed"
    return {"pc": pc, "share": float(share), "credit": max(0.0, float(h["slcsp"] - share)) if ok and not barred else 0.0, "eligible": ok, "barred": barred}


FAMILIES = [((40,), 5), ((29,), 3), ((58,), 2), ((34, 8), 2), ((36, 11, 6), 1), ((45, 43), 2), ((62, 60), 1), ((38, 36, 9), 2), ((41, 39, 12, 7), 3), ((44, 42, 15, 10, 4), 1), ((42, 40, 9, 71), 1)]
# Homes with wages: no Alaska, where the model adds the dividend to the wages. Homes that enter their income: Alaska too.
STATES = ["TX"] * 6 + ["FL"] * 3 + ["GA", "NC", "OH", "PA", "AZ", "WI", "TN", "MO", "HI"]


def home(year, kind, ages, state, wages, name="", offer=None, slcsp=None, size=None):
    adults = sum(a > 18 and a < 70 for a in ages)
    return dict(year=year, kind=kind, ages=list(ages), state=state, wages=list(wages), size=size or len(ages), name=name, offer=offer, slcsp=slcsp or 7000 * adults + 3500 * (len(ages) - adults))


def ordinary(year, n, whole, seed, states=STATES):
    r = random.Random(f"{year}-{whole}-{seed}"); out = []
    for i in range(n):
        ages = r.choices([f for f, _ in FAMILIES], [w for _, w in FAMILIES])[0]; state = r.choice(states); g = line4(year, state, len(ages))
        top = 6.0 if year == 2025 else 4.0
        total = round(100 * g * (r.uniform(0.6, 1.0) if r.random() < .05 else r.uniform(1.0, top) if r.random() < .97 else r.uniform(top, top + 2)))
        if whole: total = total // 10000 * 10000 if r.random() < .5 else total // 100 * 100
        two = len(ages) > 1 and ages[1] > 18 and r.random() < .55
        if two:
            a = round(total * r.uniform(.2, .8)); a = a // 100 * 100 if whole else a; w = [a, total - a]
        else: w = [total]
        out.append(home(year, f"ordinary, {'whole dollars' if whole else 'cents'}", ages, state, w))
    return out


def limits(year, n, seed=1, states=STATES):
    """Each whole percent (2014 also each half) met to the cent, one cent below and one above; one wage or two."""
    r = random.Random(f"limits-{year}-{seed}"); out = []
    while len(out) < 3 * n:
        ages = r.choices([f for f, _ in FAMILIES], [w for _, w in FAMILIES])[0]; state = r.choice(states); g = line4(year, state, len(ages))
        p = r.randint(100, 400); at = p * g + (g // 2 if year == 2014 and r.random() < .5 and p < 399 else 0)
        big = at >= 13107200
        two = len(ages) > 1 and ages[1] > 18 and r.random() < .5; a = round(at * r.uniform(.2, .8)) if two else 0
        for d in (-1, 0, 1): out.append(home(year, f"limit to the cent{', two wages' if two else ''}{', above 131,072' if big else ''}", ages, state, [a, at + d - a] if two else [at + d]))
    return out


def large(year, n, states=("TX", "TX", "HI")):
    r = random.Random(f"large-{year}"); out = []
    while len(out) < 3 * n:
        k = r.randint(5, 8); state = r.choice(states); ages = [44, 42] + [17 - 2 * j for j in range(k - 2)]; g = line4(year, state, k); p = r.randint(250, 400)
        if p * g < 13107300: continue
        for d in (-1, 0, 1): out.append(home(year, "limit to the cent, above 131,072", ages, state, [p * g + d]))
    return out


def large_ordinary(year, n, states=("TX", "TX", "FL", "HI")):
    r = random.Random(f"large-ordinary-{year}"); out = []
    while len(out) < n:
        k = r.randint(4, 8); state = r.choice(states); ages = [44, 42] + [17 - 2 * j for j in range(k - 2)]; g = line4(year, state, k)
        t = r.randint(13107200, 60000000 if year == 2025 else max(13107201, 400 * g))
        if year != 2025 and t > 400 * g: continue
        out.append(home(year, "ordinary, cents, above 131,072", ages, state, [t]))
    return out


def named():
    H = home; f = "named"
    return [
        H(2014, f, (40,), "TX", [2132544], "2014, single, 21,325.44"), H(2014, f, (40,), "TX", [1526000], "2014, single, 15,260"),
        H(2014, f, (34, 8), "TX", [2400000], "2014, parent and child, 24,000"), H(2014, f, (36, 11, 6), "TX", [4000000], "2014, parent and two children, 40,000"),
        H(2014, f, (41, 39, 12, 7), "TX", [3125000], "2014, couple and two children, 31,250"), H(2014, f, (40,), "TX", [3000000], "2014, single, 30,000"),
        H(2014, f, (42, 40, 71), "TX", [7800000], "2014, couple and grandmother, 78,000"),
        H(2014, f, (40,), "TX", [1149000], "2014, single, 100%"), H(2014, f, (40,), "TX", [1148999], "2014, single, a cent under 100%"),
        H(2014, f, (40,), "TX", [1522424], "2014, single, a cent under 132.5%"), H(2014, f, (40,), "TX", [1522425], "2014, single, 132.5%"), H(2014, f, (40,), "TX", [1522426], "2014, single, a cent over 132.5%"),
        H(2014, f, (40,), "TX", [4584510], "2014, single, 399%"), H(2014, f, (40,), "TX", [4596000], "2014, single, 400%"), H(2014, f, (40,), "TX", [4596001], "2014, single, a cent over 400%"),
        H(2015, f, (44, 42, 17, 15, 13, 11, 9), "AK", [16942560], "Alaska 2015, seven people, 169,425.60"),
        H(2018, f, (44, 42, 15, 10, 4), "TX", [3827739], "2018, five people, a cent under 133%"), H(2018, f, (44, 42, 15, 10, 4), "TX", [3827740], "2018, five people, 38,277.40"), H(2018, f, (44, 42, 15, 10, 4), "TX", [3827741], "2018, five people, a cent over 133%"),
        H(2020, f, (40,), "TX", [1661169], "2020, single, a cent under 133%"), H(2020, f, (40,), "TX", [1661170], "2020, single, 16,611.70"), H(2020, f, (40,), "TX", [1661171], "2020, single, a cent over 133%"),
        H(2020, f, (44, 42, 17, 15, 13, 11, 9, 7), "AK", [7223230], "Alaska 2020, eight people, 72,232.30"),
        H(2026, f, (40,), "TX", [3662099], "2026, single, a cent under 234%"), H(2026, f, (40,), "TX", [3662100], "2026, single, 36,621"), H(2026, f, (40,), "TX", [4000000], "2026, single, 40,000"),
        H(2026, f, (40,), "TX", [1565000], "2026, single, 100%"), H(2026, f, (40,), "TX", [1564999], "2026, single, a cent under 100%"), H(2026, f, (40,), "TX", [6260000], "2026, single, 400%"), H(2026, f, (40,), "TX", [6260001], "2026, single, a cent over 400%"),
        H(2027, f, (40,), "TX", [3814439], "2027, single, a cent under 239%"), H(2027, f, (40,), "TX", [3814440], "2027, single, 38,144.40"), H(2027, f, (40,), "TX", [3814441], "2027, single, a cent over 239%"),
        H(2027, f, (40,), "TX", [1596000], "2027, single, 100%"), H(2027, f, (40,), "TX", [6384000], "2027, single, 400%"),
        H(2027, f, (40, 38), "TX", [1749995, 3313765], "2027, couple, 17,499.95 and 33,137.65"),
        H(2027, f, (44, 42, 17, 15, 13, 11), "TX", [13130560], "2027, six people, 131,305.60"),
    ]


def offers(year, seed=1):
    """A worker (alone, or with a spouse) with an employer's offer: anywhere, and exactly at the limit, a cent below and above."""
    r = random.Random(f"offers-{year}-{seed}"); out = []; k = OFFER[year]
    for i in range(150):
        g = line4(year, "TX", 1); w = r.randint(10000 * g // 100 + 100, 40000 * g // 100) // 100 * 100 if r.random() < .6 else r.randint(100 * g, 400 * g)
        out.append(home(year, "offer anywhere", (40,), "TX", [w], offer=round(w * r.uniform(.02, .16)), slcsp=9000))
    exact = [w * 100 for w in range(17000, 60001, 50) if w * k % 100 == 0]
    for w in r.sample(exact, 60):
        for d in (-1, 0, 1): out.append(home(year, "offer at the limit", (40,), "TX", [w], offer=w * k // 10000 + d, slcsp=9000))
    if year == 2026:
        for w in (4000000, 3600000, 5200000, 8000000, 5000000):
            out.append(home(year, "offer at the limit", (40,), "TX", [w], f"2026, single, {w // 100:,}, offer {w * k / 1e6:,.2f}", w * k // 10000, 12000))
    return out


if __name__ == "__main__":
    for h in named(): x = law(h); print(h["name"], "|", x["pc"], round(x["share"], 2), round(x["credit"], 2))
    for y in OFFER: o = offers(y); print(y, len(o), sum(law(h)["barred"] for h in o))
    print({y: [len(ordinary(y, 300, w, 1)) for w in (True, False)] for y in (2014, 2020, 2025, 2026)}, len(limits(2026, 60)), len(large(2026, 20)), len(large_ordinary(2026, 20)))
    for y in (2014, 2015, 2018, 2020, 2026, 2027, 2025): print(y, [float(rate(y, p)) for p in (100, 132, 133, 149, 150, 186, 200, 234, 250, 299, 300, 400)])
