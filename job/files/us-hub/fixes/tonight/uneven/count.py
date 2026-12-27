"""On a GitHub runner: made-up Montana and Kansas claims with part-time work, whose weekly average is entered for each year. The law week by week (law.py) against the published version, main and the two pull requests. Prints counts and a few claims."""
import collections, datetime as dt, json, os, pathlib, pickle, random, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent
TMP = pathlib.Path("/w/uneven-tmp")
START = "unemployment_insurance_benefit_year_start_day"
TREES = {"published": ("adf8e54a8676db7c5f2c46bf21fdad6284bba4dd", "49e31d8798fc4ea410dd584d60c6e79566ecaa32"), "main": ("c6c043299944442b16242e2d433c04e0d121f578", "abf0d47a539a0bf1a82fadd920511fb64de16c16"),
         "13223": ("3d0278ba236d92090bb0adca6f70ed052bdb34da", "127b9d3c8b4ea838aacb25e2983d7bb10eb08fe6"), "13228": ("e663cb7ebfb97fb1ac6e417ffdfd22abc5ffea69", "601c9f554ec33f1c6a13dd374597c1f70e12c00c")}
RUNS = {"published": ("MT", "KS"), "main": ("MT", "KS"), "13223": ("MT",), "13228": ("KS", "MT")}
NEW = {"MT": "13223", "KS": "13228"}


def person(state, c, e, y):
    """The model's inputs for one claimant. e: n2, a2 for this year, n1, a1 for last year (None: nothing about last year), paid: the amount entered as paid before."""
    s, first = state.lower(), dt.date(y, 1, 1)
    years = [y] if e.get("n1") is None else [y - 1, y]
    same = lambda v: {k: v for k in years}
    p = {f"{s}_ui_high_quarter_wages": same(c["hq"] / 100), f"{s}_ui_base_period_wages": same(c["bp"] / 100), "weeks_unemployed": {y: e["n2"]}, f"{s}_ui_gross_weekly_earnings": {y: e["a2"] / 100},
         START: {y: (c["day"] - first).days + (1 if c["day"] >= first else 0)}}
    p.update({"ks_ui_quarters_with_wages": same(c["q"])} if state == "KS" else {"mt_ui_second_high_quarter_wages": same(c["h2"] / 100)})
    if len(years) == 2:
        p["weeks_unemployed"][y - 1], p[f"{s}_ui_gross_weekly_earnings"][y - 1] = e["n1"], e["a1"] / 100
        p[START][y - 1] = (c["day"] - dt.date(y - 1, 1, 1)).days + 1
    if e.get("paid") is not None:
        p[f"{s}_ui_benefits_already_paid_reported"] = {y: e["paid"]}
    return p


def worker(tree, core, name):
    sys.path[:0] = [core, tree]
    os.chdir(tree)
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us import CountryTaxBenefitSystem
    import policyengine_us
    assert policyengine_us.__file__.startswith(tree), policyengine_us.__file__
    system = CountryTaxBenefitSystem()
    known, out, began = set(system.variables), {}, time.time()
    for key, rows in pickle.load(open(TMP / "claims.pkl", "rb")).items():
        state, kind, form, y = key
        if state not in RUNS[name] or (name == "13228" and state == "MT" and form not in ("average", "example")):
            continue
        amounts = []
        for at in range(0, len(rows), 1000):
            people = {f"p{i}": {k: v for k, v in person(state, c, e, y).items() if k in known} for i, (c, e) in enumerate(rows[at:at + 1000])}
            b = SimulationBuilder()
            b.set_default_period(y)
            years = {y - 1: state, y: state}
            s = b.build_from_dict(system, {"people": people, "households": {"h": {"members": list(people), "state_code": years}}})
            amounts += [float(v) for v in s.calculate(state.lower() + "_ui", y)]
        out["|".join(map(str, key))] = amounts
    json.dump(out, open(TMP / f"{name}.json", "w"))
    print(name, "done:", sum(map(len, out.values())), "rows in", round(time.time() - began), "s", flush=True)


if len(sys.argv) > 1 and sys.argv[1] == "worker":
    worker(*sys.argv[2:])
    sys.exit()

sys.path[:0] = [str(HERE)]
import law as L

R = random.Random(20261227)
N = int(os.environ.get("N", "1000"))
BEYOND = os.environ.get("BEYOND") == "1"  # claims with 1 to 8 weeks out of work after the maximum is used up
KINDS = ("new claim, January to June", "new claim, July to December", "claim from the year before")
UNEVEN = ("some weeks without work", "small changes", "wide changes", "one week above the limit, else none, counted", "one week above the limit, else even, counted")
PATTERNS = ("no work", "even", *UNEVEN[:3], "one week above the limit, else none, left out", "one week above the limit, else even, left out", *UNEVEN[3:])


def wages(state, day):
    low, high = (L.at(t, day) for t in L.LIMITS[state])
    raw = R.uniform(0.6 * low, 1.4 * high)  # the weekly amount before the limits
    if state == "KS":
        hq, q = int(raw / 0.0425 * 100), R.choice([2, 3, 4])
        return dict(hq=hq, q=q, bp=hq + max(int(hq * (q - 1) * R.uniform(0.05, 1)), q - 1))
    share = R.uniform(0.3, 1)
    hq = int(raw / 0.019 / (1 + share) * 100)
    h2 = int(hq * share)
    return dict(hq=hq, h2=h2, bp=hq + h2 + int(2 * h2 * R.random()))


def sequence(pattern, limit, n):
    """Weekly earnings in cents for n weeks. limit: dollars at which a week stops counting."""
    u = lambda a, b: int(100 * limit * R.uniform(a, b))
    if pattern == "no work":
        return [0] * n
    if pattern == "even":
        return [u(0.02, 0.98)] * n
    if pattern == "some weeks without work":
        e, share = u(0.05, 0.98), R.uniform(0.1, 0.9)
        return [e if R.random() < share else 0 for _ in range(n)]
    if pattern == "small changes":
        e = u(0.05, 0.88)
        return [int(e * R.uniform(0.9, 1.1)) for _ in range(n)]
    if pattern == "wide changes":
        e = u(0.05, 0.57)
        return [int(e * R.uniform(0.3, 1.7)) for _ in range(n)]
    return [0 if "else none" in pattern else u(0.02, 0.98)] * n


def average(weeks):
    return (2 * sum(weeks) + len(weeks)) // (2 * len(weeks))  # to the cent


def draw(state, kind, pattern):
    """One claim: wages, first day, the weeks of each year, and the lawful amounts. None if it doesn't fit the kind."""
    old = kind == KINDS[2]
    y = R.choice([2025, 2026, 2027] if old else [2024, 2025, 2026])
    first = dt.date(y - old, 1, 1)
    day = R.choice([d for d in (first + dt.timedelta(i) for i in range(365)) if d.weekday() == 6 and (old or (d.month > 6) == (kind == KINDS[1]))])
    c = dict(day=day, **wages(state, day))
    t = L.RULES[state][0](c, day) or L.RULES[state][0](c, dt.date(y, 1, 1))
    if not t:
        return None
    limit = t[0] * (1 if state == "KS" else 2)
    seq = sequence(pattern, limit, 53)
    longest = L.weeks_to_the_maximum(state, t, seq)
    end = dt.date(day.year, 12, 31)
    room1 = ((end - day).days + 7) // 7  # weeks that begin by December 31
    if old:
        n1 = R.randint(1, min(room1, longest))
        if longest <= n1 or room1 >= 52:
            return None
        n2 = R.randint(1, min(52 - room1, longest - n1)) if not BEYOND else longest - n1 + R.randint(1, 8)
    else:
        n1, n2 = 0, R.randint(1, min(room1, longest)) if not BEYOND else longest + R.randint(1, 8)
    if n1 + n2 > 53 or n2 > (52 - room1 if old else room1):
        return None
    seq = seq[:n1 + n2]
    if "above the limit" in pattern:
        if n1 + n2 < 2:
            return None
        seq[R.randrange(len(seq))] = int(100 * limit * R.uniform(1.0, 1.5)) + 1
    w1, w2 = seq[:n1], seq[n1:]
    before, due = L.law(state, c, [w1, w2])
    if "left out" in pattern:
        w1, w2 = ([e for e in w if e < 100 * limit] for w in (w1, w2))
        if not w2 or (old and not w1):
            return None
    c.update(y=y, pattern=pattern, w1=w1, w2=w2, law=due, before=before, t=t)
    # the waiting week is the first week that counts; the others are the paid weeks
    where = next(i for i, e in enumerate(w1 + w2) if e < 100 * limit)
    last = L.weeks_to_the_maximum(state, t, w1 + w2)  # later weeks are not paid
    paid1 = [e for i, e in enumerate(w1) if i != where and i < last] or w1
    paid2 = [e for i, e in enumerate(w2, len(w1)) if i != where and i < last] or w2
    c["paid"] = (paid1, paid2)
    if pattern in UNEVEN and all(len(set(p)) < 2 for p in (paid1, paid2) if p):
        return None  # even within each year
    return c


def entries(state, c, form):
    """What the claimant enters."""
    (p1, p2), old, W = c["paid"], bool(c["w1"]), c["t"][0]
    e = dict(n2=len(c["w2"]))
    if form == "average of all claimed weeks":
        p1, p2 = c["w1"], c["w2"]
    if "at least a quarter" in form:  # each week counts as at least a quarter of the weekly amount
        p1, p2 = ([max(x, 25 * W) for x in p] for p in (p1, p2))
    if form.startswith("trial"):  # average of the weeks with work, and the number of the others
        e.update(z2=sum(x == 0 for x in p2), z1=sum(x == 0 for x in p1) if old else None)
        p1, p2 = ([x for x in p if x] or [0] for p in (p1, p2))
    e["a2"] = average(p2)
    if old and "nothing about last year" not in form:
        e.update(n1=len(c["w1"]), a1=average(p1))
    if "amount paid before" in form:
        e["paid"] = c["before"]
    return e


FORMS = ("average", "average of all claimed weeks", "average, amount paid before", "average, amount paid before, nothing about last year", "average with each week at least a quarter", "average with each week at least a quarter, amount paid before", "average, nothing about last year")
G, C = collections.defaultdict(list), {}
for state in ("MT", "KS"):
    for kind in KINDS:
        for pattern in PATTERNS:
            have = []
            while len(have) < N:
                c = draw(state, kind, pattern)
                if c:
                    have.append(c)
            C[state, kind, pattern] = have
            for form in FORMS:
                if ("amount paid" in form or "nothing about" in form) and kind != KINDS[2] or form in (FORMS[1], FORMS[4], FORMS[5]) and pattern not in UNEVEN:
                    continue
                for c in have:
                    e = entries(state, c, form)
                    c.setdefault("e", {})[form] = e
                    key = (state, kind, form, c["y"])
                    c.setdefault("at", {})[form] = (key, len(G[key]))
                    G[key].append((c, e))
# the report's two rows for Montana, and two like them for Kansas
d = dt.date
EXAMPLES = []
for state, title, c, w1, w2 in (
    ("MT", "ten weeks at $0, ten at $400, then 8 at $0", dict(day=d(2025, 7, 6), hq=1000000, h2=1000000, bp=4000000), [20000] + [0] * 10 + [40000] * 10, [0] * 8),
    ("MT", "July 2026, weeks at $0 and $200", dict(day=d(2026, 7, 5), hq=300000, h2=300000, bp=900000), [], [10000, 0, 20000]),
    ("KS", "five weeks at $0, five at $300, then 8 at $0", dict(day=d(2025, 7, 6), hq=1000000, q=4, bp=3000000), [15000] + [0] * 5 + [30000] * 5, [0] * 8),
    ("KS", "July 2026, weeks at $0 and $150", dict(day=d(2026, 7, 5), hq=300000, q=4, bp=1200000), [], [7500, 0, 15000])):
    before, due = L.law(state, c, [w1, w2])
    c.update(y=2026, w1=w1, w2=w2, law=due, before=before, t=L.RULES[state][0](c, c["day"]), paid=(w1[1:], w2 if w1 else w2[1:]))
    for form in FORMS:
        if w1 or not ("amount paid" in form or "nothing about" in form):
            e, key = entries(state, c, form), (state, title, "example", 2026)
            EXAMPLES.append((state, title, form, c, e, key, len(G[key])))
            G[key].append((c, e))

CORE = next(p for p in sys.path if "/runtime/core-" in p)
TMP.mkdir(exist_ok=True)
pickle.dump({k: [({q: c[q] for q in ("day", "hq", "h2", "bp", "q") if q in c}, e) for c, e in rows] for k, rows in G.items()}, open(TMP / "claims.pkl", "wb"))
print("weeks after the maximum:", BEYOND, "| claims in a cell:", N)
print("rows", sum(map(len, G.values())), "| core", CORE.rsplit("/", 1)[1], flush=True)
A = {}
for name, (sha, want) in TREES.items():  # one tree after another
    tree = f"/w/tree-{name}"
    git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    assert git("rev-parse", "HEAD") == sha and git("write-tree") == want, name
    print(name, "is", sha, flush=True)
    assert not subprocess.run([sys.executable, "-I", "-B", __file__, "worker", tree, CORE, name]).returncode, "a worker failed"
    A[name] = json.load(open(TMP / f"{name}.json"))
runs = lambda name, key, i: A[name]["|".join(map(str, key))][i]
near = lambda a, b: abs(a - b) < 0.006

print("\n## the rows of the report, and two for Kansas (published, main, pull request; law)")
for state, title, form, c, e, key, i in EXAMPLES:
    print(f"{state} | {title} | {form} | {e} | published {runs('published', key, i)} | main {runs('main', key, i)} | now {runs(NEW[state], key, i)} | law {c['law']} | by hand {L.main_rule(state, c, e, 2026)}, {L.now_rule(state, c, e, 2026)}")

print("\n## runs against the hand versions of the rules (differences), Montana on both pull requests")
for form in FORMS:
    for state in ("MT", "KS"):
        t = collections.Counter()
        for (s, kind, pattern), have in C.items():
            for c in have if s == state else []:
                if form in c["at"]:
                    e, (key, i) = c["e"][form], c["at"][form]
                    a, b, now = runs("published", key, i), runs("main", key, i), runs(NEW[state], key, i)
                    t["rows"] += 1
                    t["published is not main"] += not near(a, b)
                    t["main is not the hand rule"] += not near(b, L.main_rule(state, c, e, c["y"]))
                    off = not near(now, L.now_rule(state, c, e, c["y"]))
                    t["now is not the hand rule"] += off
                    if off and t["now is not the hand rule"] < 4:
                        print("   ", state, form, kind, pattern, "now", now, "hand", L.now_rule(state, c, e, c["y"]), "main", b, "law", c["law"], c["day"], e, c["t"])
                    if state == "MT" and form == "average":
                        t["Montana differs on 13228"] += not near(now, runs("13228", key, i))
        print(state, "|", form, "|", dict(t), flush=True)


def tally(rows):
    """rows: (law, before, now, claim)"""
    t, most = collections.Counter(), 0.0
    for due, old, now, _ in rows:
        t["drawn"] += 1
        t["right before"] += near(old, due)
        t["right now"] += near(now, due)
        if near(now, old):
            continue
        t["moved"] += 1
        far = abs(now - due) - abs(old - due)
        t["further" if far > 0.006 else "nearer" if far < -0.006 else "equal"] += 1
        most = max(most, far)
    ratio = "none further" if not t["further"] else f"{t['nearer'] / t['further']:.1f} to 1"
    return f"{t['drawn']} | {t['moved']} | {t['nearer']} | {t['further']} | {t['equal']} | {most:,.2f} | {ratio} | {t['right before']} | {t['right now']}"


def rows_of(state, kind, pattern, form, old="published", oldform=None):
    out = []
    for c in C[state, kind, pattern]:
        if form not in c["at"]:
            return []
        key, i = c["at"][form]
        k0, i0 = c["at"][oldform or form]
        out.append((c["law"], runs(old, k0, i0), runs(NEW[state], key, i), c))
    return out


HEAD = "drawn | moved | nearer | further | equally far | most further | nearer to further | right before | right now"
for old, forms in (("published", FORMS), ("main", FORMS[:1])):
    for form in forms:
        print(f"\n## entered: {form}. Against {old}\nstate | claim | pattern | {HEAD}")
        for state in ("MT", "KS"):
            pooled = collections.defaultdict(list)
            for pattern in PATTERNS:
                both = []
                for kind in KINDS:
                    rows = rows_of(state, kind, pattern, form, old)
                    if rows:
                        print(f"{state} | {kind} | {pattern} | {tally(rows)}")
                        both += rows
                        pooled[kind, "uneven" if pattern in UNEVEN[:3] else "counted above the limit" if pattern in UNEVEN else "even or none"] += rows
                if both:
                    print(f"{state} | ALL | {pattern} | {tally(both)}")
            for k in sorted(pooled):
                print(f"{state} | {k[0]} | POOLED {k[1]} | {tally(pooled[k])}")
            if form == FORMS[0]:
                for kind in KINDS:  # some earnings entered: a quarter of them even, the others uneven
                    print(f"{state} | {kind} | POOLED even and the three uneven patterns | {tally([r for q in PATTERNS[1:5] for r in rows_of(state, kind, q, form, old)])}")
                print(f"{state} | ALL | POOLED even and the three uneven patterns | {tally([r for kind in KINDS for q in PATTERNS[1:5] for r in rows_of(state, kind, q, form, old)])}")

print(f"\n## each week counted as at least a quarter of the weekly amount, against the published version with the plain average\nstate | claim | pattern | {HEAD} | furthest from the law now")
for state in ("MT", "KS"):
    for pattern in UNEVEN:
        for kind in KINDS:
            rows = rows_of(state, kind, pattern, FORMS[4], "published", FORMS[0])
            print(f"{state} | {kind} | {pattern} | {tally(rows)} | {max(abs(q[2] - q[0]) for q in rows):.2f}")

print(f"\n## by hand: a trial input with the number of claimed weeks without earnings, the weekly amount being the average of the other weeks, against the published version with the plain average\nstate | claim | pattern | {HEAD} | furthest from the law now")
for state in ("MT", "KS"):
    for pattern in UNEVEN:
        for kind in KINDS:
            rows = []
            for c in C[state, kind, pattern]:
                e = entries(state, c, "trial")
                key, i = c["at"][FORMS[0]]
                rows.append((c["law"], runs("published", key, i), L.now_rule(state, c, e, c["y"], e["z1"], e["z2"]), c))
            print(f"{state} | {kind} | {pattern} | {tally(rows)} | {max(abs(q[2] - q[0]) for q in rows):.2f}")


print(f"\n## by hand, Kansas: the amount paid before entered, and all of last year's weeks after the waiting week counted as paid, against the published version\nstate | claim | pattern | {HEAD}")
for form in (FORMS[2], FORMS[5]):
    for pattern in PATTERNS if form == FORMS[2] else UNEVEN:
        rows = []
        for c in C["KS", KINDS[2], pattern]:
            key, i = c["at"][form]
            rows.append((c["law"], runs("published", key, i), L.now_rule("KS", c, c["e"][form], c["y"], all_weeks=True), c))
        print(f"KS | {form} | {pattern} | {tally(rows)}")

print(f"\n## some weeks without work, by the weekly amount and by the pay in weeks with work\nstate | claim | group | {HEAD}")
for state in ("MT", "KS"):
    for kind in KINDS[1:]:
        rows = rows_of(state, kind, UNEVEN[0], FORMS[0])
        groups = collections.defaultdict(list)
        for r in rows:
            c = r[3]
            W, (low, high), top = c["t"][0], (L.at(x, c["day"]) for x in L.LIMITS[state]), max(c["w1"] + c["w2"]) / 100
            groups["W at the " + ("minimum" if W == low else "maximum" if W == high else "own wages")].append(r)
            groups["pay in weeks with work: " + ("a: up to 1/4 of W" if top <= W / 4 else "b: 1/4 to 1/2 of W" if top <= W / 2 else "c: 1/2 to 1 of W" if top < W else "d: W or more")].append(r)
            share = sum(x > 0 for x in c["w1"] + c["w2"]) / len(c["w1"] + c["w2"])
            groups["share of weeks with work: " + ("a: under 1/3" if share < 1 / 3 else "b: 1/3 to 2/3" if share <= 2 / 3 else "c: over 2/3")].append(r)
            groups["weeks this year: " + ("a: 1 to 4" if len(c["w2"]) < 5 else "b: 5 to 9" if len(c["w2"]) < 10 else "c: 10 or more")].append(r)
        for g in sorted(groups):
            print(f"{state} | {kind} | {g} | {tally(groups[g])}")


def crosses(c, which=(0, 1)):
    """Whether in one of the years some paid weeks are below a quarter of the weekly amount and others above."""
    quarter = 100 * (c["t"][0] // 4) if "h2" in c else 25 * c["t"][0]
    return any(min(p) < quarter < max(p) for p in (c["paid"][w] for w in which) if p)


def over(state, c, w):
    """Dollars a week by which the average overstates the pay in the paid weeks of one year."""
    p = c["paid"][w]
    return float(L.one(state, c["t"], average(p)) - sum(L.one(state, c["t"], x) for x in p) / len(p)) if p else 0.0


print("\n## who ends further from the law than in the published version (average entered)")
for state in ("MT", "KS"):
    for kind in KINDS:
        t, by, losers = collections.Counter(), collections.defaultdict(collections.Counter), []
        for pattern in UNEVEN[:3]:
            for due, old, now, c in rows_of(state, kind, pattern, "average"):
                if near(old, now):
                    continue
                far = abs(now - due) - abs(old - due)
                end = "further" if far > 0.006 else "nearer or equal"
                low, high = (L.at(x, c["day"]) for x in L.LIMITS[state])
                W = c["t"][0]
                x1, x2 = over(state, c, 0), over(state, c, 1)
                worst = max(x1, x2) / W
                by["weekly amount at the " + ("minimum" if W == low else "maximum" if W == high else "own wages")][end] += 1
                by["some weeks below and some above a quarter: " + str(crosses(c))][end] += 1
                by["the average overstates a week's pay by " + ("under 1%" if worst < 0.01 else "1 to 5%" if worst < 0.05 else "5 to 10%" if worst < 0.1 else "over 10%") + " of the weekly amount"][end] += 1
                if c["w1"]:
                    by["maximum used up this year: " + str(c["before"] + c["law"] >= c["t"][1] - 0.01)][end] += 1
                    by["uneven this year: " + str(x2 > 0.5) + ", last year: " + str(x1 > 0.5)][end] += 1
                by["weeks this year " + ("1 to 4" if len(c["w2"]) < 5 else "5 to 9" if len(c["w2"]) < 10 else "10 to 19" if len(c["w2"]) < 20 else "20 or more")][end] += 1
                by["now " + ("too high" if now > due else "too low") + ", published " + ("too high" if old > due + 0.006 else "too low" if old < due - 0.006 else "right")][end] += 1
                if end == "further":
                    losers.append((round(far, 2), "law", due, "published", old, "now", now, pattern, str(c["day"]), "W, maximum", c["t"][:2], "weeks", len(c["w1"]), len(c["w2"]), "entered", c["e"]["average"], "paid before", c["before"], "overstated a week", round(x1, 2), round(x2, 2)))
        print(f"--- {state} | {kind}")
        for k in sorted(by):
            print(f"   {k}: nearer or equal {by[k]['nearer or equal']}, further {by[k]['further']}")
        for x in sorted(losers, key=lambda x: -x[0])[:4]:
            print("   ", x)
        random.Random(1).shuffle(losers)
        for x in losers[:3]:
            print("    at random:", x)

print("\n## twins: the same entries, but the same earnings in every week (by hand; only claims that move)\nstate | claim | pattern | moved | twin nearer | twin further | uneven nearer | uneven further | largest share of uneven claims that keeps five to one")
for state in ("MT", "KS"):
    for kind in KINDS:
        for pattern in UNEVEN[:3]:
            t = collections.Counter()
            for due, old, now, c in rows_of(state, kind, pattern, "average"):
                if near(old, now):
                    continue
                e = c["e"]["average"]
                twin = L.law(state, c, [[e["a1"]] * e["n1"] if e.get("n1") else [], [e["a2"]] * e["n2"]])[1]
                t["moved"] += 1
                for who, right in (("twin", twin), ("uneven", due)):
                    far = abs(now - right) - abs(old - right)
                    t[who + (" further" if far > 0.006 else " nearer" if far < -0.006 else " equal")] += 1
            # share u of uneven claims: ((1-u) TN + u UN) = 5 ((1-u) TF + u UF)
            TN, TF, UN, UF = (t[k] for k in ("twin nearer", "twin further", "uneven nearer", "uneven further"))
            slope = (TN - 5 * TF) - (UN - 5 * UF)
            u = min((TN - 5 * TF) / slope, 1) if slope > 0 else 1
            print(f"{state} | {kind} | {pattern} | {t['moved']} | {TN} | {TF} | {UN} | {UF} | {u:.0%}")
print("COUNT DONE")
