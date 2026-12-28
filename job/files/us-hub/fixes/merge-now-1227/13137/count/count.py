"""On a GitHub runner: married couples of whom a parent or a child in the same home could claim both or one, in the Census Bureau's public CPS ASEC files, and what two versions of the joint filing test do to them.
Census marks no married person as a dependent, so this uses a stand-in: a parent or child of either spouse lives there with more income than the couple together, and each spouse is
under 19, or a full-time student under 24, or has gross income other than Social Security below the qualifying relative limit. Incomes are for the year before the survey. Prints counts only."""
import io, sys, time, urllib.request, zipfile
import numpy as np, pandas as pd

RULES = {2022: (1_150, 400, 25_900, 12_950, 1_400), 2023: (1_250, 400, 27_700, 13_850, 1_500), 2024: (1_300, 450, 29_200, 14_600, 1_550)}
WANT = ["PH_SEQ", "A_LINENO", "A_SPOUSE", "A_AGE", "DEP_STAT", "SS_VAL", "INT_VAL", "DIV_VAL", "WSAL_VAL", "SEMP_VAL", "FRSE_VAL", "UC_VAL", "PNSN_VAL", "ANN_VAL", "RNT_VAL", "MARSUPWT", "PEPAR1", "PEPAR2", "PTOTVAL", "A_HSCOL", "A_FTPT"]
LIMIT = {2022: 4_400, 2023: 4_700, 2024: 5_050}


def taxed(ss, other, b1, b2):
    c = other + ss / 2
    one = min(ss / 2, max(0, c - b1) / 2)
    return 0.0 if c < b1 else one if c < b2 else min(0.85 * (c - b2) + min(one, (b2 - b1) / 2), 0.85 * ss)


def judge(p, rule, one=False):
    """Income of the claimed spouses that counts: on main, with the change (base zero for a claimed spouse's benefits, both excused under the limits), with the other open change
    (main for a couple with one claimed spouse), by law with the benefits a joint return would tax, and by law with base zero. one: only the first spouse is claimed; the other
    has a tax unit alone, and the model taxes those benefits as a single filer's."""
    floor, plus, joint, single, extra = rule
    earned, un, ss, aged = zip(*p)
    mine = (0,) if one else (0, 1)
    zero = [taxed(ss[i], earned[i] + un[i], 0, 0) for i in (0, 1)]
    model = [zero[0], taxed(ss[1], earned[1] + un[1], 25_000, 34_000)] if one else zero
    before = []
    for i in mine:
        add = extra * aged[i]
        u, g = un[i] + zero[i], earned[i] + un[i] + zero[i]
        before.append(u > floor + add or g > min(single, max(floor, earned[i] + plus)) + add or earned[i] > single + add)
    limit = min(joint, max(floor, sum(earned) + plus)) + extra * sum(aged)
    def test(benefits):
        return sum(earned) + sum(un) + sum(benefits) > limit or any(un[i] + benefits[i] > floor for i in mine)
    t = taxed(sum(ss), sum(earned) + sum(un), 32_000, 44_000)
    share = [t * ss[i] / sum(ss) if sum(ss) else 0 for i in (0, 1)]
    whole = [earned[i] + un[i] + ss[i] for i in mine]
    money = lambda f: sum(a for a, x in zip(whole, f) if x)
    every = lambda fails: money([fails] * 2)
    return money(before), every(test(model)), money(before) if one else every(test(share)), every(test(share)), every(test(zero))


assert abs(taxed(14_400, 0, 0, 0) - 6_120) < 1e-6 and taxed(12_000, 0, 32_000, 44_000) == 0
R = (1_350, 450, 31_500, 15_750, 1_600)
assert judge([(6_000, 300, 0, 0), (5_000, 200, 0, 0)], R) == (0, 11_500, 11_500, 11_500, 11_500)
assert judge([(0, 0, 6_000, 1), (0, 0, 6_000, 1)], R) == (0, 12_000, 0, 0, 12_000)
assert judge([(1_000, 0, 0, 0), (40_000, 0, 0, 0)], R, True) == (0, 1_000, 0, 1_000, 1_000)
assert judge([(17_000, 0, 0, 0), (0, 0, 0, 0)], R) == (17_000, 0, 0, 0, 0)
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
    d["gross"] = sum(d[c].clip(lower=0) for c in ("WSAL_VAL", "SEMP_VAL", "FRSE_VAL", "INT_VAL", "DIV_VAL", "UC_VAL", "PNSN_VAL", "ANN_VAL", "RNT_VAL"))
    d["can"] = (d.A_AGE < 19) | ((d.A_AGE < 24) & (d.A_HSCOL > 0) & (d.A_FTPT == 1)) | (d.gross < LIMIT[year - 1])
    m = d.merge(d, left_on=["PH_SEQ", "A_SPOUSE"], right_on=["PH_SEQ", "A_LINENO"], suffixes=("", "_s"))
    m = m[(m.A_SPOUSE > 0) & (m.A_LINENO < m.A_LINENO_s)].reset_index(drop=True)
    homes = {h: g for h, g in d[d.PH_SEQ.isin(m.PH_SEQ[m.can | m.can_s])].groupby("PH_SEQ")}
    keep = []
    for _, r in m.iterrows():
        ok = False
        if r.can or r.can_s:
            two = {r.A_LINENO, r.A_LINENO_s}
            parents = {r.PEPAR1, r.PEPAR2, r.PEPAR1_s, r.PEPAR2_s} - {0, -1}
            for _, q in homes[r.PH_SEQ].iterrows():
                if q.A_LINENO in two or q.A_AGE < 19:
                    continue
                if (q.A_LINENO in parents or {q.PEPAR1, q.PEPAR2} & two) and q.PTOTVAL > r.PTOTVAL + r.PTOTVAL_s:
                    ok = True
        keep.append(ok)
    m = m[np.array(keep)]
    print("  married couples of whom a parent or child at home could claim at least one:", len(m), "in the sample,", round(m.w.sum()), "weighted; both:", int((m.can & m.can_s).sum()), flush=True)
    for _, r in m.iterrows():
        p = []
        for s in ("", "_s"):
            v = lambda c: max(0.0, float(r[c + s]))
            p.append((v("WSAL_VAL") + v("SEMP_VAL") + v("FRSE_VAL"), v("INT_VAL") + v("DIV_VAL") + v("UC_VAL") + v("PNSN_VAL") + v("ANN_VAL") + v("RNT_VAL"), v("SS_VAL"), int(r["A_AGE" + s] >= 65)))
        one = not (r.can and r.can_s)
        if one and not r.can: p = p[::-1]
        old = max(r.A_AGE, r.A_AGE_s) >= 62
        rows.append((year, "one claimable" if one else "both claimable", "one spouse 62 or more" if old else "both under 25" if max(r.A_AGE, r.A_AGE_s) < 25 else "between", sum(q[2] for q in p) > 0, r.w / 3, *judge(p, RULES[year - 1], one)))
t = pd.DataFrame(rows, columns=["year", "who", "kind", "has_ss", "w", "main", "change", "other", "joint", "zero"])
print("== three surveys together; weights are a yearly average")
for key, g in t.groupby(["who", "kind", "has_ss"]):
    print(*key, "| in the sample", len(g), "| couples", round(g.w.sum()), "| the change moves", int((g.main != g.change).sum()), "| the other", int((g.main != g.other).sum()))
def show(name, g, a, b, by):
    x, z = (g[a] - g[by]).abs(), (g[b] - g[by]).abs()
    n, f = z < x - 0.5, z > x + 0.5
    mean = lambda q, d: round(np.average(d[q], weights=g.w[q])) if q.any() else 0
    print(f"{name} | {b} against {a} by {by} | nearer {int(n.sum())} (weighted {round(g.w[n].sum())}, mean ${mean(n, x - z):,}, largest ${round((x - z)[n].max()) if n.any() else 0:,}) | further {int(f.sum())} (weighted {round(g.w[f].sum())}, mean ${mean(f, z - x):,}, largest ${round((z - x)[f].max()) if f.any() else 0:,}) | right on {a} {int((x < 0.5).sum())}, on {b} {int((z < 0.5).sum())} of {len(g)}")
for by in ("joint", "zero"):
    for a, b in (("main", "change"), ("main", "other"), ("other", "change")):
        for name, g in [("all", t), *t.groupby("who"), *t.groupby(["who", "has_ss"])]:
            show(name, g, a, b, by)
print("SUMMARY: done")
