"""draw.py : the families. A parent of 40 who doesn't qualify for SSI and a blind child. Money is a month."""
import random
YEARS = range(2011, 2028)
ONE = dict(zip(YEARS, (674, 698, 710, 721, 733, 733, 735, 750, 771, 783, 794, 841, 914, 943, 967, 994, 1029)))
def families(year):
    rng = random.Random(f"13212 child {year}"); one = ONE[year]; out = []
    # Named: a housed and a homeless child at the parent's wages where the model's SSI ends, in steps of $20.
    for homeless in (True, False):
        for more in range(-20, 161, 20): out.append(dict(wages=4 * one + 125 + more, benefits=0, homeless=homeless, age=10, named=True))
    for _ in range(40):
        kind = rng.random(); f = dict(wages=0, benefits=0, homeless=True, age=rng.randint(3, 17), named=False)
        if kind < .3: f["wages"] = rng.randint(100, 4 * one)
        elif kind < .6: f["wages"] = 4 * one + rng.randint(60, 400)
        elif kind < .75: f["wages"] = rng.randint(4 * one, 8 * one)
        elif kind < .9: f["benefits"] = rng.randint(100, 2 * one + 300)
        out.append(f)
    return out
