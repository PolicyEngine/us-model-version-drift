"""On a GitHub runner: the checker's own draw. Made-up claims, the law worked out week by week here (no code from the change), entries left out in many ways, the model at three commits."""
import collections, datetime as dt, json, math, os, pathlib, pickle, random, subprocess, sys, time
from fractions import Fraction as Fr

F = pathlib.Path(os.environ["PROBEDIR"])
TMP = pathlib.Path("/w/mycount-tmp")
word = lambda n: (F / n).read_text().split()[0]
START, REC, HAS, SINCE = "unemployment_insurance_benefit_year_start_day", "unemployment_insurance_received_in_prior_benefit_year", "unemployment_insurance_has_prior_benefit_year", "unemployment_insurance_insured_wages_since_prior_benefit_year"
REPORTED = ("ks_ui_benefits_already_paid_reported", "mt_ui_benefits_already_paid_reported")


def worker(tree, core, name):
    sys.path[:0] = [core, tree]
    os.chdir(tree)
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us import CountryTaxBenefitSystem
    import policyengine_us
    assert policyengine_us.__file__.startswith(tree)
    system = CountryTaxBenefitSystem()
    known = set(system.variables)

    def run(people, state, y):
        for p in people.values():
            for k in list(p):
                if k not in known:
                    assert k in REPORTED, k
                    del p[k]
        b = SimulationBuilder()
        b.set_default_period(y)
        years = {y - 1: state, y: state}
        s = b.build_from_dict(system, {"people": people, "households": {f"h{i}": {"members": [n], "state_code": years} for i, n in enumerate(people)}})
        return [float(v) for v in s.calculate(state.lower() + "_ui", y)]

    fix = lambda p: {k: {int(a): v for a, v in w.items()} for k, w in p.items()}
    out = {"houses": []}
    for h in json.load(open(F / "houses.json")):
        people = {"a": fix(h["person"])}
        if h["beside"]:
            people["b"] = fix(h["beside"])
        try:
            out["houses"].append(run(people, h["state"], h["y"])[0])
        except Exception as e:
            out["houses"].append(repr(e)[:200])
    for (state, kind, y), rows in pickle.load(open(TMP / "claims.pkl", "rb")).items():
        if name == "mt" and state == "KS":
            continue
        amounts = []
        for at in range(0, len(rows), 1000):
            part = rows[at:at + 1000]
            people = {f"p{i}": dict(r["entries"]) for i, r in enumerate(part)}
            if "beside" in kind:
                people["else"] = OTHER[state](y)
            amounts += run(people, state, y)[:len(part)]
        out[f"{state}|{kind}|{y}"] = amounts
    json.dump(out, open(TMP / f"{name}.json", "w"))
    print(name, "done", flush=True)


OTHER = {"KS": lambda y: {"ks_ui_high_quarter_wages": {y - 1: 9000, y: 9000}, "ks_ui_base_period_wages": {y - 1: 20000, y: 20000}, "ks_ui_quarters_with_wages": {y - 1: 3, y: 3}, "weeks_unemployed": {y - 1: 4, y: 4}, "ks_ui_gross_weekly_earnings": {y - 1: 50, y: 50}, START: {y - 1: 200, y: 20}, REC: {y - 1: True, y: True}, HAS: {y - 1: True, y: True}, SINCE: {y - 1: 9000, y: 9000}},
         "MT": lambda y: {"mt_ui_high_quarter_wages": {y - 1: 9000, y: 9000}, "mt_ui_second_high_quarter_wages": {y - 1: 8000, y: 8000}, "mt_ui_base_period_wages": {y - 1: 20000, y: 20000}, "weeks_unemployed": {y - 1: 4, y: 4}, "mt_ui_gross_weekly_earnings": {y - 1: 50, y: 50}, START: {y - 1: 200, y: 20}, REC: {y - 1: True, y: True}, SINCE: {y - 1: 9000, y: 9000}}}
if len(sys.argv) > 1 and sys.argv[1] == "worker":
    worker(*sys.argv[2:])
    sys.exit()

# ---- the law, in whole cents ----
def at(table, day):
    return [v for d, v in table if d <= (day.year if day >= dt.date(day.year, 7, 1) else day.year - 1)][-1]


KSMAX, KSMIN = [(2022, 560), (2023, 589), (2024, 612), (2025, 637), (2026, 663)], [(2022, 140), (2023, 147), (2024, 153), (2025, 159), (2026, 165)]
MTMAX, MTMIN = [(2023, 698), (2024, 732), (2025, 767), (2026, 804)], [(2023, 207), (2024, 217), (2025, 228), (2026, 239)]
MTAAW = [(2023, 5379328), (2024, 5639342), (2025, 5910664), (2026, 6198712)]


def ks_terms(c, day):
    """weekly amount, total, weeks, on the limits of `day`; None if nothing is payable. Wages in cents."""
    def amounts(hq, bp, q):
        wba = min(max(425 * hq // 1000000, at(KSMIN, day)), at(KSMAX, day))  # 4.25%, whole dollars
        return (wba, min(16 * wba, bp // 300), 16) if bp >= 3000 * wba and q >= 2 else None
    wba = min(max(425 * c["hq"] // 1000000, at(KSMIN, day)), at(KSMAX, day))
    if c["prior"] and c["since"] < 800 * wba:
        if c["paid_before"] and c["since"] <= 0:
            return None
        return amounts(*c["left"]) if c["left"] else None
    return amounts(c["hq"], c["bp"], c["q"])


def ks_week(wba, earn):  # cents in, dollars out
    if earn >= 100 * wba:
        return None  # no week of unemployment
    return math.floor(Fr(100 * wba) - max(Fr(earn) - Fr(25 * wba), 0)) // 100


def mt_terms(c, day):
    hq, h2, bp = c["hq"], c["h2"], c["bp"]
    aaw = at(MTAAW, day)
    if not ((2 * bp >= 3 * hq and 100 * bp >= 7 * aaw) or 2 * bp >= aaw):
        return None
    wba = min(max(bp // 10000, 19 * (hq + h2) // 100000, at(MTMIN, day)), at(MTMAX, day))
    weeks = 8 + 2 * min(max(math.floor(Fr(bp, hq) * 4) - 4, 0), 8)
    if c["prior"] and c["since"] < min(-(-3 * hq // 13), 600 * wba):
        return None
    return wba, weeks * wba, 10 ** 6


def mt_week(wba, earn):
    if earn >= 200 * wba:
        return None
    return max(Fr(wba) - Fr(max(earn // 100 - wba // 4, 0), 2), 0)


def pay(terms, week, parts):
    """The benefit in each part of a benefit year. parts: lists of weekly earnings in cents."""
    out, waited, paid, weeks = [], False, Fr(0), 0
    for part in parts:
        now = Fr(0)
        for earn in part:
            p = week(terms[0], earn)
            if p is None:
                continue
            if not waited:
                waited = True
                continue
            if weeks < terms[2]:
                p = min(p, terms[1] - paid)
                paid, now, weeks = paid + p, now + p, weeks + (p > 0)
        out.append(float(now))
    return out


RULES = {"KS": (ks_terms, ks_week), "MT": (mt_terms, mt_week)}


def law(state, c, parts):
    terms, week = RULES[state]
    t = terms(c, c["day"])
    return pay(t, week, parts) if t else [0.0] * len(parts)


def january(state, c, part, y):
    """What main gives: January 1's amounts, a new waiting week, a new maximum."""
    terms, week = RULES[state]
    t = terms(c, dt.date(y, 1, 1))
    return pay(t, week, [part])[0] if t else 0.0


def held(state, c, part, y, zero=False):
    """Main's result between the least and the most that the claim's own amounts give."""
    terms, week = RULES[state]
    t = terms(c, c["day"])
    if not t:
        return 0.0
    ps = [week(t[0], e) for e in part]
    ps = [p for p in ps if p is not None]
    most = float(min(sum(ps[:t[2]]), t[1]))
    least = pay(t, week, [part])[0] if zero else 0.0
    return min(max(january(state, c, part, y), least), most)


R = random.Random(20261227)
cents = lambda a, b: R.randrange(int(a * 100), int(b * 100))


def draw(state):
    y = R.choice([2026, 2027])
    first = dt.date(y - 1, 1, 1)
    sundays = [first + dt.timedelta(i) for i in range(365) if (first + dt.timedelta(i)).weekday() == 6]
    # half of them near July 1 or near a limit of the wages
    day = R.choice([d for d in sundays if d.month in (5, 6, 7, 8)] if R.random() < 0.5 else sundays)
    out = lambda d: (dt.date(y, 1, 1) - d).days
    c = dict(y=y, day=day, prior=R.random() < 0.6, left=None)
    c["paid_before"] = c["prior"]
    if state == "KS":
        hq = cents(3000, 22000)
        share = Fr(R.randrange(15, 300), 100)
        q = R.choice([2, 3, 4])
        c.update(hq=hq, q=q, bp=hq + min(int(hq * share), (q - 1) * hq))
        c["bp"] = max(c["bp"], hq + q - 1)
        limits = [8 * at(KSMAX, day), 8 * at(KSMAX, dt.date(y, 1, 1)), 8 * at(KSMIN, day), 8 * at(KSMIN, dt.date(y, 1, 1)), 7000, 30000]
    else:
        hq = cents(2500, 34000)
        h2 = int(hq * Fr(R.randrange(20, 101), 100))
        rest = int(2 * h2 * Fr(R.randrange(0, 101), 100))
        c.update(hq=hq, h2=h2, bp=hq + h2 + rest)
        limits = [6 * at(MTMAX, day), 6 * at(MTMAX, dt.date(y, 1, 1)), 6 * at(MTMIN, day), 6 * at(MTMIN, dt.date(y, 1, 1)), -(-3 * hq // 1300), 7000, 30000]
    c["since"] = max(R.choice(limits) * 100 + R.choice([0, 0, -1, 1, -5000, 5000, 20000]), 1) if c["prior"] else 0
    room1, room2 = min(out(day) // 7, 26), min((364 - out(day)) // 7, 26)
    n1 = R.randint(0, max(room1, 0)) if R.random() < 0.85 else 0
    n2 = R.randint(1, max(room2, 1))
    wba = (RULES[state][0]({**c, "prior": False}, day) or (300,))[0]
    def weekly():
        r = R.random()
        return 0 if r < 0.5 else cents(1, wba * 0.25) if r < 0.6 else cents(wba * 0.25, wba * 0.99)
    e1, e2 = weekly(), weekly()
    full = R.randint(0, n1) if e1 and R.random() < 0.4 else 0  # some weeks of last year without earnings
    c.update(n1=n1, n2=n2, e1=e1, e2=e2, w1=[0] * full + [e1] * (n1 - full), w2=[e2] * n2, mixed=full > 0)
    return c


def entries(state, c, last, this_extra=(), day1="own", drop=(), days=None):
    """The model's inputs. `last` False: nothing about last year."""
    y, s = c["y"], state.lower()
    e = {START: {y: -(dt.date(y, 1, 1) - c["day"]).days}}
    pairs = {"weeks_unemployed": (c["n1"], c["n2"]), f"{s}_ui_gross_weekly_earnings": (c["e1"] / 100, c["e2"] / 100), REC: (c["paid_before"],) * 2, SINCE: (c["since"] / 100,) * 2,
             f"{s}_ui_high_quarter_wages": (c["hq"] / 100,) * 2, f"{s}_ui_base_period_wages": (c["bp"] / 100,) * 2}
    if state == "KS":
        pairs[HAS] = (c["prior"],) * 2
        pairs["ks_ui_quarters_with_wages"] = (c["q"],) * 2
    else:
        pairs["mt_ui_second_high_quarter_wages"] = (c["h2"] / 100,) * 2
    for k, (a, b) in pairs.items():
        e[k] = {y: b}
        if last and k not in drop:
            e[k][y - 1] = a
    if last and day1 is not None:
        d = c["day"] if day1 == "own" else c["day"] - dt.timedelta(364)
        e[START][y - 1] = 0 if day1 == "zero" else (d - dt.date(y - 1, 1, 1)).days + 1 if d >= dt.date(y - 1, 1, 1) else (d - dt.date(y - 1, 1, 1)).days
    for k, v in this_extra:
        e[k] = v
    return e


G = collections.defaultdict(list)
for state in ("KS", "MT"):
    s, n = state.lower(), 0
    wages = {f"{s}_ui_high_quarter_wages", f"{s}_ui_base_period_wages", "ks_ui_quarters_with_wages", "mt_ui_second_high_quarter_wages"}
    since, earned = {SINCE}, {f"{s}_ui_gross_weekly_earnings"}
    while n < 1500:
        c = draw(state)
        y = c["y"]
        paid1, due = law(state, c, [c["w1"], c["w2"]])
        fresh = law(state, c, [c["w2"]])[0]  # nothing of this claim before January 1
        eligible = RULES[state][0](c, c["day"]) is not None
        if not eligible and R.random() < 0.8:
            continue
        n += 1
        main = january(state, c, c["w2"], y)
        put = lambda kind, e, right, rule=None: G[(state, kind, y)].append(dict(entries=e, law=right, main=main, rule=rule, c={k: str(v) if k == "day" else v for k, v in c.items() if k not in ("w1", "w2")}, paid1=paid1))
        back, back0 = held(state, c, c["w2"], y), held(state, c, c["w2"], y, True)
        plain = not c["mixed"]  # last year's own result can only be worked out if every week had the same earnings
        amount = (f"{s}_ui", {y - 1: paid1})
        reported = (f"{s}_ui_benefits_already_paid_reported", {y: paid1})
        if plain:
            put("own day, all entered", entries(state, c, True), due, due if c["n1"] and eligible else back)
            put("day blank, all entered, this claim's weeks", entries(state, c, True, day1=None), due, back)
            put("day zero, all entered, this claim's weeks", entries(state, c, True, day1="zero"), due, back)
            put("day blank, all entered, an older claim's weeks", entries(state, c, True, day1=None), fresh, back)
            put("older day, all entered, an older claim's weeks", entries(state, c, True, day1="older"), fresh, back)
            put("day blank, beside somebody with all entered", entries(state, c, True, day1=None), due, back)
            put("weeks left out", entries(state, c, True, drop={"weeks_unemployed"}), due, back)
            put("weeks left out, beside somebody with all entered", entries(state, c, True, drop={"weeks_unemployed"}), due, back)
            if c["prior"]:
                put("pay since left out", entries(state, c, True, drop=since), due)
                put("pay since left out, beside somebody with all entered", entries(state, c, True, drop=since), due)
                put("history left out", entries(state, c, True, drop={SINCE, REC, HAS}), due)
        put("nothing about last year", entries(state, c, False), due, back)
        if paid1 or eligible:
            put("amount entered this year, day blank, all else entered", entries(state, c, True, [reported], day1=None), due, None if paid1 else back0)
            put("amount entered this year, own day, all else entered", entries(state, c, True, [reported]), due, due if paid1 else None)
            put("amount entered this year, nothing about last year", entries(state, c, False, [reported]), due, None if paid1 else back0)
        if state == "KS" and paid1:
            put("last year's benefit, own day, everything", entries(state, c, True, [amount]), due, due)
            put("last year's benefit, own day, weeks, earnings, no wages", entries(state, c, True, [amount], drop=wages), due, due)
            put("last year's benefit, day blank, everything", entries(state, c, True, [amount], day1=None), due, back)
            put("last year's benefit, own day, earnings, no weeks" + (" (none earned)" if not c["e1"] else ""), entries(state, c, True, [amount], drop={"weeks_unemployed"}), due, back if c["e1"] else due)
            put("last year's benefit, own day, no earnings, no weeks, no wages" + (" (none earned)" if not c["e1"] else ""), entries(state, c, True, [amount], drop={"weeks_unemployed", *wages, *earned}), due, due if not c["e1"] else None)

CORE = next(p for p in sys.path if "/runtime/core-" in p)
TMP.mkdir(exist_ok=True)
for name in ("now", "mt", "main"):
    tree = f"/w/{name}-tree"
    git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word(f"{name}.base")]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if name != "main":
        git("apply", "--index", str(F / f"{name}.patch"))
        assert git("write-tree") == word(f"{name}.tree"), "another tree"
    print(name, "is", word(f"{name}.head"), flush=True)
pickle.dump(dict(G), open(TMP / "claims.pkl", "wb"))
print("rows", sum(map(len, G.values())), flush=True)
for name in ("now", "mt", "main"):
    assert not subprocess.run([sys.executable, "-I", "-B", __file__, "worker", f"/w/{name}-tree", CORE, name]).returncode, "a worker failed"
A = {name: json.load(open(TMP / f"{name}.json")) for name in ("now", "mt", "main")}

print("## households")
for i, h in enumerate(json.load(open(F / "houses.json"))):
    v = {k: A[k]["houses"][i] for k in A}
    good = all(isinstance(x, float) for x in (v["now"], v["main"])) and abs(v["now"] - h["now"]) < 0.01 and abs(v["main"] - h["main"]) < 0.01 and (h["state"] == "KS" or v["mt"] == v["now"])
    print("ok " if good else "BAD", h["name"], "| by hand now", h["now"], "main", h["main"], "| runs", v, flush=True)

print("## counts: right on both | only now | only on main | neither | further, by up to | model not main's by hand | model not the rule by hand | Montana's own commit differs")
near = lambda a, b: abs(a - b) < 0.006
for state, kind in sorted({k[:2] for k in G}):
    t, most, badmain, badrule, badmt, rows, losers = collections.Counter(), 0, 0, 0, 0, 0, []
    for y in (2026, 2027):
        for i, r in enumerate(G.get((state, kind, y), [])):
            key = f"{state}|{kind}|{y}"
            now, main, right = A["now"][key][i], A["main"][key][i], r["law"]
            rows += 1
            t[(near(now, right), near(main, right))] += 1
            worse = abs(now - right) - abs(main - right)
            if worse > 0.006:
                t["further"] += 1
                most = max(most, worse)
                losers.append((round(worse, 2), "now", now, "law", right, "main", main, "paid before", r["paid1"], r["c"]))
            badmain += not near(main, r["main"])
            if r["rule"] is not None and not near(now, r["rule"]):
                badrule += 1
                if badrule <= 2:
                    print("   rule differs:", now, r["rule"], "main", main, "law", right, r["c"])
            if state == "MT":
                badmt += not near(A["mt"][key][i], now)
    print(f"{state} | {kind} | {rows}: {t[(True, True)]} | {t[(True, False)]} | {t[(False, True)]} | {t[(False, False)]} | further {t['further']} by up to {most:.2f} | main {badmain} | rule {badrule} | mt {badmt}", flush=True)
    for x in sorted(losers, key=lambda x: -x[0])[:3]:
        print("     further:", x)
for state in ("KS", "MT"):
    for one, two in (("day blank, all entered, this claim's weeks", "day blank, beside somebody with all entered"), ("weeks left out", "weeks left out, beside somebody with all entered"), ("pay since left out", "pay since left out, beside somebody with all entered"), ("day blank, all entered, this claim's weeks", "day zero, all entered, this claim's weeks")):
        print(state, one, "/", two, "differ:", sum(not near(a, b) for y in (2026, 2027) for a, b in zip(A["now"].get(f"{state}|{one}|{y}", []), A["now"].get(f"{state}|{two}|{y}", []))))
