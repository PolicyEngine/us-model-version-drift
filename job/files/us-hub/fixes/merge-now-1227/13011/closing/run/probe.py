import pathlib, random, sys
sys.path.insert(1, str(pathlib.Path(__file__).resolve().parent))
from collections import Counter
from table import limit, situation
from policyengine_us import Simulation
R = random.Random(13011); wrong, total, low = Counter(), Counter(), []
for year in range(2021, 2027):
    fam, want = [], []
    for month in (1, 10):
        for size in range(2, 16):
            D = limit(year, month, size)
            for extra, what in ((0, "last cent"), (12, "next cent"), (1, "a cent a year more")):
                cents = D * 1200 + extra
                splits = [("one earner", [cents]), ("two equal", [cents // 2, cents - cents // 2])] + [("two unequal", [a, cents - a]) for a in (R.randrange(1, cents) for _ in range(4))]
                for kind, parts in splits:
                    if len(parts) + 1 > size: continue
                    fam.append(dict(earners=[p / 100 for p in parts], kids=[4] + [14] * (size - len(parts) - 1), county="DALLAS_COUNTY_TX", care=12000)); want.append((month, size, what, kind, extra != 12))
    sim = Simulation(situation=situation(fam, year))
    got = {m: sim.calculate("tx_ccs_income_eligible", f"{year}-{m:02d}") for m in (1, 10)}
    sizes = sim.calculate("tx_ccs_family_size", f"{year}-01")
    for i, (month, size, what, kind, yes) in enumerate(want):
        assert int(sizes[i]) == size
        start = f"Oct {year if month == 10 else year - 1}"; total[start, what, kind] += 1
        if bool(got[month][i]) != yes: wrong[start, what, kind] += 1
print("differs from the printed table, whole cents a month (wrong of all), families of 2 to 15")
for start in sorted({k[0] for k in total}, key=lambda s: s[-4:]):
    print(start, "|", "; ".join(f"{w}, {k}: {wrong[start, w, k]} of {total[start, w, k]}" for (s, w, k) in total if s == start))
for name, year, f in (("four, 2026", 2026, dict(earners=[46020.70, 46020.70], kids=[4, 6], county="DALLAS_COUNTY_TX", care=12000)), ("ten, 2024", 2024, dict(earners=[57813.19, 57813.19], kids=[4, 6, 13, 14, 15, 16, 17, 17], county="DALLAS_COUNTY_TX", care=12000))):
    sim = Simulation(situation=situation([f], year)); months = [bool(sim.calculate("tx_ccs_income_eligible", f"{year}-{m:02d}")[0]) for m in range(1, 13)]
    print(name, "monthly income", float(sim.calculate("tx_ccs_countable_income", f"{year}-01")[0]), "eligible months", sum(months), "tx_ccs", round(float(sum(sim.calculate("tx_ccs", f"{year}-{m:02d}")[0] for m in range(1, 13))), 2))
