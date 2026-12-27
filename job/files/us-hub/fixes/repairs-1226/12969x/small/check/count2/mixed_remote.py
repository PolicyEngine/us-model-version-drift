"""On a GitHub runner: made-up Kansas claims that run past January 1, drawn and worked out here by week from the statute, against the model's ks_ui on four trees. Prints counts and a few losers, and the amounts of houses.json."""
import collections, datetime as dt, json, os, pathlib, random, subprocess, sys, time
from fractions import Fraction as Fr
from math import floor, ceil

F = pathlib.Path(os.environ["PROBEDIR"])
TMP = pathlib.Path("/w/mixed-tmp")
D = "unemployment_insurance_benefit_year_start_day"; HQ = "ks_ui_high_quarter_wages"; BP = "ks_ui_base_period_wages"; QS = "ks_ui_quarters_with_wages"
WK = "weeks_unemployed"; EA = "ks_ui_gross_weekly_earnings"; REP = "ks_ui_benefits_already_paid_reported"; PRIOR = "unemployment_insurance_has_prior_benefit_year"; INS = "unemployment_insurance_insured_wages_since_prior_benefit_year"
AFTER = "_after_removal"


def worker(tree, core, name):
    sys.path[:0] = [core, tree]
    os.chdir(tree)
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us import CountryTaxBenefitSystem
    import policyengine_us
    assert policyengine_us.__file__.startswith(tree)
    system = CountryTaxBenefitSystem()
    amounts = {}
    for group, claims in json.load(open(TMP / "claims.json")).items():
        amounts[group] = [None] * len(claims)
        alone = group == "houses"
        for y in sorted({c["y"] for c in claims}):
            at = [i for i, c in enumerate(claims) if c["y"] == y]
            size = 1 if alone else 1000
            for s in range(0, len(at), size):
                part = at[s:s + size]
                people = {f"p{i}": {k: {int(a): b for a, b in v.items()} for k, v in claims[i]["p"].items() if not (name == "main" and k == REP)} for i in part}
                builder = SimulationBuilder()
                builder.set_default_period(y)
                sim = builder.build_from_dict(system, {"people": people, "households": {"household": {"members": list(people), "state_code": {y - 1: "KS", y: "KS"}}}})
                for i, a in zip(part, sim.calculate("ks_ui", y)):
                    amounts[group][i] = float(a)
    json.dump(amounts, open(TMP / f"{name}.json", "w"))
    print(name, "done", flush=True)


if len(sys.argv) > 1 and sys.argv[1] == "worker":
    worker(*sys.argv[2:])
    sys.exit()

CORE = next(p for p in sys.path if "/runtime/core-" in p)
TMP.mkdir(exist_ok=True)
word = lambda n: (F / n).read_text().split()[0]
for name, sha in (("now", word("base")), ("simple", word("base")), ("exact", word("base")), ("main", word("main"))):
    tree = f"/w/{name}-tree"
    git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if name != "main":
        git("apply", "--index", str(F / f"{name}.patch"))
        assert git("write-tree") == word(f"{name}.tree.txt"), "another tree"
        print(name, "is", word("head" if name == "now" else f"{name}.head"))
    else:
        print(name, "is", sha)

# ---- the law, by week, in cents and fractions. K.S.A. 44-703(d), (m), 44-704(b) to (g) and (j), 44-705(d)(1) and (e); Kansas Register notices.
LIMITS = [(dt.date(2026, 7, 1), 165, 663), (dt.date(2025, 7, 1), 159, 637), (dt.date(2024, 7, 1), 153, 612), (dt.date(2023, 7, 1), 147, 589), (dt.date(2022, 7, 1), 140, 560)]


def weekly(high, start):
    low, top = next((a, b) for d, a, b in LIMITS if start >= d)
    return floor(min(max(Fr(high, 100) * Fr(425, 10000), low), top))


def pays(w, earned):
    e = Fr(earned, 100)
    return floor(w - max(e - Fr(w, 4), 0)) if e < w else 0


def law(c):
    """What the claim pays in each year; the earnings of every week out of work are given in order."""
    w_all = weekly(c["high"], c["start"])
    keeps = not c["prior"] or Fr(c["insured"], 100) >= 8 * w_all
    high, total, q = (c["high"], c["total"], c["q"]) if keeps else c["left"]
    w = weekly(high, c["start"])
    ok = Fr(total, 100) >= 30 * w and q >= 2
    most = floor(min(26 * w, Fr(total, 300)))
    paid, n, waited, got = [0, 0], 0, False, 0
    for k in (0, 1):
        for e in c["weeks"][k]:
            a = pays(w, e) if ok else 0
            if not a:
                continue
            if not waited:
                waited = True
                continue
            if n == 16 or got == most:
                continue
            a = min(a, most - got)
            got += a; n += 1; paid[k] += a
    return paid, w, ok


R = random.Random(78)


def draw(mixed, short=False):
    while True:
        y = R.choice([2024, 2025, 2026, 2027])
        jan = dt.date(y - 1, 1, 1)
        first = jan + dt.timedelta((6 - jan.weekday()) % 7)
        start = first + dt.timedelta(7 * R.randrange(0, 52))
        if start >= dt.date(y, 1, 1):
            continue
        fit = ceil((dt.date(y, 1, 1) - start).days / 7)
        n = R.randint(2, min(fit, 20)) if fit >= 2 else 0
        if n < (3 if mixed else 2):
            continue
        high = R.choice([R.randint(340000, 2400000), R.randint(600000, 1600000)])
        q = R.randint(2, 4)
        total = min(high * q - R.randint(0, 100), int(high * R.uniform(1.4, q)))
        total = max(total, high + q - 1)
        w = weekly(high, start)
        partial = R.randint(ceil(25.01 * w), 100 * w - 1)
        if mixed:
            k = R.randint(1, n - 1)
            last = [partial] * k + [0] * (n - k)
            R.shuffle(last)
        else:
            last = [partial] * n
        this = [R.choice([0, 0, partial])] * R.randint(1, 20)
        prior = R.random() < 0.3
        c = dict(y=y, start=start, high=high, total=total, q=q, prior=prior, insured=0, left=(0, 0, 0), weeks=(last, this), partial=partial)
        if prior:
            c["insured"] = R.choice([R.randint(100, 8 * w * 100), R.randint(8 * w * 100, 12 * w * 100)])
            a = R.randint(0, high // 2)
            b = min(a + R.randint(0, total // 3), total - (high - a) - q)
            if b < a or total - b > q * (high - a):
                continue
            c["left"] = (high - a, total - b, q)
        paid, own, ok = law(c)
        if ok and paid[0] > 0:
            c.update(paid=paid, w=own)
            return c


def entries(c, wages, weeks, how):
    y, s = c["y"], c["start"]
    p = {HQ: {y: c["high"] / 100}, BP: {y: c["total"] / 100}, QS: {y: c["q"]}, WK: {y: len(c["weeks"][1])}, EA: {y - 1: c["partial"] / 100, y: c["weeks"][1][0] / 100}, D: {y - 1: s.timetuple().tm_yday, y: (s - dt.date(y, 1, 1)).days}}
    if c["prior"]:
        p[PRIOR] = {y - 1: True, y: True}; p[INS] = {y - 1: c["insured"] / 100, y: c["insured"] / 100}
        for k, v in zip((HQ, BP, QS), c["left"]):
            p[k + AFTER] = {y: v / 100 if k != QS else v}
    if wages:
        for k in (HQ, BP, QS, *([HQ + AFTER, BP + AFTER, QS + AFTER] if c["prior"] else [])):
            p[k][y - 1] = p[k][y]
    if weeks:
        p[WK][y - 1] = len(c["weeks"][0])
    if how == "ks_ui":
        p["ks_ui"] = {y - 1: c["paid"][0]}
    elif how == "reported":
        p[REP] = {y: c["paid"][0]}
    return dict(y=y, law=c["paid"][1], p=p, c={k: str(v) if k == "start" else v for k, v in c.items() if k != "weeks"}, last=len(c["weeks"][0]), full=sum(e == 0 for e in c["weeks"][0]))


G = {}
def group(name, mixed, wages, weeks, how, n=1000):
    G[name] = [entries(draw(mixed), wages, weeks, how if how != "either" else ("ks_ui", "reported")[i % 2]) for i in range(n)]


group("1 all weeks partial, no wages, weeks entered, ks_ui", False, False, True, "ks_ui")
group("2 all weeks partial, no wages, weeks entered, reported", False, False, True, "reported")
group("3 all weeks partial, no wages, WEEKS BLANK, ks_ui", False, False, False, "ks_ui")
group("4 some weeks full, no wages, weeks entered, either", True, False, True, "either")
group("5 some weeks full, no wages, WEEKS BLANK, ks_ui", True, False, False, "ks_ui")
group("6 some weeks full, WAGES and weeks entered, ks_ui", True, True, True, "ks_ui")
group("7 some weeks full, WAGES entered, weeks blank, ks_ui", True, True, False, "ks_ui")
group("8 some weeks full, WAGES and weeks entered, reported", True, True, True, "reported")
group("9 all weeks partial, WAGES and weeks entered, the model's own", False, True, True, "none")
group("10 all weeks partial, WAGES and weeks entered, ks_ui", False, True, True, "ks_ui")
G["houses"] = json.load(open(F / "houses.json"))
json.dump(G, open(TMP / "claims.json", "w"))
for names in (("now", "simple"), ("exact", "main")):
    running = [subprocess.Popen([sys.executable, "-I", "-B", __file__, "worker", f"/w/{n}-tree", CORE, n]) for n in names]
    assert not [p for p in running if p.wait()], "a worker failed"
A = {n: json.load(open(TMP / f"{n}.json")) for n in ("now", "simple", "exact", "main")}
near = lambda a, b: abs(a - b) < 0.005
for g, claims in G.items():
    if g == "houses":
        print("## houses: law | now | simple | exact | main")
        for i, h in enumerate(claims):
            print("  ", h["name"], "|", h["law"], "|", " | ".join(f"{A[n][g][i]:.2f}" for n in ("now", "simple", "exact", "main")))
        continue
    print("##", g, len(claims))
    for n in ("now", "simple", "exact"):
        t, worst = collections.Counter(), []
        for i, h in enumerate(claims):
            law_, a, m = h["law"], A[n][g][i], A["main"][g][i]
            t["both" if near(a, law_) and near(m, law_) else "only new" if near(a, law_) else "only main" if near(m, law_) else "neither"] += 1
            far = abs(a - law_) - abs(m - law_)
            t["further"] += far > 0.005
            if far > 0.005 and a < law_:
                t["further, too little"] += 1
            if far > 0.005:
                worst.append((round(far, 2), law_, a, m, h["y"], h["c"]["start"], "w", h["c"]["w"], "earned", h["c"]["partial"], "paid", h["c"]["paid"][0], "weeks last", h["last"], "full", h["full"], "weeks now", h["p"][WK][h["y"]] ))
        print(f"   {n}: " + " | ".join(f"{k} {t[k]}" for k in ("both", "only new", "only main", "neither", "further", "further, too little")), "| most further", max([w[0] for w in worst], default=0))
        for w in sorted(worst, reverse=True)[:3]:
            print("      ", w)
print("COUNT DONE")
