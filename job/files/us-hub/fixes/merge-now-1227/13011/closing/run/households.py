import json, pathlib, random, sys
sys.path.insert(1, str(pathlib.Path(__file__).resolve().parent))
from table import limit, situation
COUNTIES = "DALLAS HARRIS BEXAR EL_PASO TRAVIS POTTER BRAZOS WEBB SMITH TARRANT HIDALGO NUECES".split()


def ordinary(seed=13011):
    R = random.Random(seed); out = []
    for i in range(200):
        size = R.choice((2, 3, 3, 4, 4, 5, 6)); adults = 1 if size == 2 else R.choice((1, 2)); year = 2023 + i % 4
        top = 12 * limit(year, 1, size); pay = R.uniform(0.25, 1.15) * top; share = R.uniform(0.3, 1) if adults == 2 else 1
        kids = [R.randint(0, 5)] + [R.randint(0, 16) for _ in range(size - adults - 1)]
        out.append((year, dict(earners=[round(pay * share, 2)] + ([round(pay * (1 - share), 2)] if adults == 2 else []), kids=kids, county=COUNTIES[i % 12] + "_COUNTY_TX", care=600 * 12 * sum(k < 13 for k in kids))))
    return out


if __name__ == "__main__":
    from policyengine_us import Simulation
    homes = ordinary(); same = months = 0; rows = {}
    for year in range(2023, 2027):
        mine = [(n, f) for n, (y, f) in enumerate(homes) if y == year]; sim = Simulation(situation=situation([f for _, f in mine], year))
        ok = [sim.calculate("tx_ccs_income_eligible", f"{year}-{m:02d}") for m in range(1, 13)]; pay = [sim.calculate("tx_ccs", f"{year}-{m:02d}") for m in range(1, 13)]
        for i, (n, f) in enumerate(mine):
            cents = round(sum(f["earners"]) * 100 / 12); size = len(f["earners"]) + len(f["kids"])
            for m in range(12):
                months += 1; same += bool(ok[m][i]) == (cents <= 100 * limit(year, m + 1, size))
            rows[n] = (year, f["county"][:-10], size, round(sum(f["earners"]), 2), sum(bool(o[i]) for o in ok), round(float(sum(p[i] for p in pay)), 2))
    print(f"200 ordinary families, {months} months: income eligible as printed in {same}"); print("yearly subsidy in all", round(sum(r[-1] for r in rows.values()), 2))
    file = pathlib.Path("/w/ordinary.json")
    if sys.argv[1] == "new commit": file.write_text(json.dumps(rows))
    else:
        new = {int(k): v for k, v in json.loads(file.read_text()).items()}; moved = [n for n in rows if abs(new[n][-1] - rows[n][-1]) > 0.5]
        print(len(moved), "move by more than 50 cents; year, area, size, yearly pay, eligible months and subsidy: main -> new commit")
        for n in sorted(moved, key=lambda n: -abs(new[n][-1] - rows[n][-1]))[:55]: print(*rows[n], "->", *new[n][-2:])
