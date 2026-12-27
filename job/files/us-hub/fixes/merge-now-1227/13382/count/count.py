"""On a GitHub runner: how common are married couples who are both dependents on somebody else's return, in the Census Bureau's public CPS ASEC files, and what does the joint filing test do to them?
Census marks dependents itself (DEP_STAT). Incomes are for the year before the survey. Prints counts only."""
import io, sys, time, urllib.request, zipfile
import numpy as np, pandas as pd

RULES = {2022: (1_150, 400, 25_900, 12_950, 1_400), 2023: (1_250, 400, 27_700, 13_850, 1_500), 2024: (1_300, 450, 29_200, 14_600, 1_550)}
WANT = ["PH_SEQ", "A_LINENO", "A_SPOUSE", "A_AGE", "DEP_STAT", "SS_VAL", "INT_VAL", "DIV_VAL", "WSAL_VAL", "SEMP_VAL", "FRSE_VAL", "UC_VAL", "PNSN_VAL", "ANN_VAL", "RNT_VAL", "MARSUPWT"]


def taxed(ss, other, b1, b2):
    c = other + ss / 2
    one = min(ss / 2, max(0, c - b1) / 2)
    return 0.0 if c < b1 else one if c < b2 else min(0.85 * (c - b2) + min(one, (b2 - b1) / 2), 0.85 * ss)


def judge(p, rule):
    """Counted income of the two dependents: before the change, with it, by the joint-return reading for benefits and by the zero-base reading."""
    floor, plus, joint, single, extra = rule
    earned, un, ss, aged = zip(*p)
    own = [taxed(ss[i], earned[i] + un[i], 0, 0) for i in (0, 1)]
    all_in = [earned[i] + un[i] + ss[i] for i in (0, 1)]
    before = []
    for i in (0, 1):
        add = extra * aged[i]
        u, g = un[i] + own[i], earned[i] + un[i] + own[i]
        before.append(u > floor + add or g > min(single, max(floor, earned[i] + plus)) + add or earned[i] > single + add)
    limit = min(joint, max(floor, sum(earned) + plus)) + extra * sum(aged)
    def test(benefits):
        return sum(earned) + sum(un) + sum(benefits) > limit or any(un[i] + benefits[i] > floor for i in (0, 1))
    zero = test(own)
    after = [(zero and earned[i] + un[i] + own[i] > 0) or (not zero and before[i]) for i in (0, 1)]
    t = taxed(sum(ss), sum(earned) + sum(un), 32_000, 44_000)
    share = [t * ss[i] / sum(ss) if sum(ss) else 0 for i in (0, 1)]
    together = test(share)
    by_joint = [together and all_in[i] > 0 for i in (0, 1)]
    by_zero = [zero and all_in[i] > 0 for i in (0, 1)]
    money = lambda f: sum(a for a, x in zip(all_in, f) if x)
    return money(before), money(after), money(by_joint), money(by_zero)


assert abs(taxed(14_400, 0, 0, 0) - 6_120) < 1e-6 and taxed(12_000, 0, 32_000, 44_000) == 0
assert judge([(6_000, 300, 0, 0), (5_000, 200, 0, 0)], (1_350, 450, 31_500, 15_750, 1_600)) == (0, 11_500, 11_500, 11_500)
assert judge([(0, 0, 6_000, 1), (0, 0, 6_000, 1)], (1_350, 450, 31_500, 15_750, 1_600)) == (0, 12_000, 0, 12_000)
rows = []
for year in (2023, 2024, 2025):
    url = f"https://www2.census.gov/programs-surveys/cps/datasets/{year}/march/asecpub{year % 100}csv.zip"
    for tried in range(3):
        try:
            data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=300).read(); break
        except Exception as error:
            print(year, "try", tried, type(error).__name__, error, flush=True); time.sleep(20)
    else:
        sys.exit("the file didn't open")
    z = zipfile.ZipFile(io.BytesIO(data))
    name = next(n for n in z.namelist() if n.lower().startswith("pppub"))
    head = pd.read_csv(z.open(name), nrows=0).columns
    d = pd.read_csv(z.open(name), usecols=[c for c in WANT if c in head])
    print(year, url, len(data), "bytes", len(d), "people, missing columns", [c for c in WANT if c not in head], flush=True)
    for c in WANT:
        if c not in d: d[c] = 0
    d["w"] = d.MARSUPWT / (100 if d.MARSUPWT.sum() > 1e9 else 1)
    print("  people in all", round(d.w.sum() / 1e6, 1), "million; dependents of 18 or more", round(d.w[(d.DEP_STAT > 0) & (d.A_AGE >= 18)].sum() / 1e6, 2), "million", flush=True)
    m = d.merge(d, left_on=["PH_SEQ", "A_SPOUSE"], right_on=["PH_SEQ", "A_LINENO"], suffixes=("", "_s"))
    m = m[(m.A_SPOUSE > 0) & (m.A_LINENO < m.A_LINENO_s)]
    print("  married couples", round(m.w.sum() / 1e6, 1), "million; one spouse a dependent", int(((m.DEP_STAT > 0) != (m.DEP_STAT_s > 0)).sum()), "in the sample; both", int(((m.DEP_STAT > 0) & (m.DEP_STAT_s > 0)).sum()), flush=True)
    m = m[(m.DEP_STAT > 0) & (m.DEP_STAT_s > 0)]
    for _, r in m.iterrows():
        p = []
        for s in ("", "_s"):
            v = lambda c: max(0.0, float(r[c + s]))
            p.append((v("WSAL_VAL") + v("SEMP_VAL") + v("FRSE_VAL"), v("INT_VAL") + v("DIV_VAL") + v("UC_VAL") + v("PNSN_VAL") + v("ANN_VAL") + v("RNT_VAL"), v("SS_VAL"), int(r["A_AGE" + s] >= 65)))
        old = max(r.A_AGE, r.A_AGE_s) >= 62
        rows.append((year, "older (one spouse 62 or more)" if old else "both under 25" if max(r.A_AGE, r.A_AGE_s) < 25 else "between", sum(q[2] for q in p) > 0, r.w / 3, *judge(p, RULES[year - 1])))
t = pd.DataFrame(rows, columns=["year", "kind", "has_ss", "w", "before", "after", "joint", "zero"])
print("== couples who are both dependents, three surveys together; weights are a yearly average")
for (kind, ss), g in t.groupby(["kind", "has_ss"]):
    print(kind, "| Social Security:", ss, "| in the sample", len(g), "| couples", round(g.w.sum()), "| move", int((g.before != g.after).sum()), "| weighted", round(g.w[g.before != g.after].sum()))
for reading in ("joint", "zero"):
    a, b = (t.before - t[reading]).abs(), (t.after - t[reading]).abs()
    for kind, g in [("all", t), *t.groupby("kind")]:
        i = g.index
        n, f = b[i] < a[i] - 0.5, b[i] > a[i] + 0.5
        print(f"reading {reading} | {kind} | nearer {int(n.sum())} (weighted {round(g.w[n].sum())}, mean ${round(np.average((a - b)[i][n], weights=g.w[n])) if n.any() else 0:,}) | further {int(f.sum())} (weighted {round(g.w[f].sum())}, mean ${round(np.average((b - a)[i][f], weights=g.w[f])) if f.any() else 0:,})")
print("SUMMARY: done")
