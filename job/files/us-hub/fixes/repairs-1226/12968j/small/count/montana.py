"""On a GitHub runner, after count_remote.py: Montana's made-up claims through the model on main and on the new commit, against the law. Counts and a few losers."""
import collections, datetime as dt, json, os, pathlib, pickle, random, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
CLAIMS = HERE.parents[2] / "12968h/small/claims"
TMP = pathlib.Path("/w/count-tmp")
NAMES = dict(h="mt_ui_high_quarter_wages", s="mt_ui_second_high_quarter_wages", b="mt_ui_base_period_wages", weeks="weeks_unemployed", earned="mt_ui_gross_weekly_earnings", day="unemployment_insurance_benefit_year_start_day",
             was_paid="unemployment_insurance_received_in_prior_benefit_year", covered="unemployment_insurance_insured_wages_since_prior_benefit_year", paid_entered="mt_ui_benefits_already_paid_reported")
MONEY = {"h", "s", "b", "earned", "covered", "paid_entered"}


def worker(tree, core, name):
    """The model's mt_ui for every claim, with the checkout at `tree`."""
    sys.path[:0] = [core, tree]
    os.chdir(tree)
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us import CountryTaxBenefitSystem
    import policyengine_us
    assert policyengine_us.__file__.startswith(tree), policyengine_us.__file__
    system = CountryTaxBenefitSystem()
    amounts = {}
    for group, claims in pickle.load(open(TMP / "montana.pkl", "rb")).items():
        amounts[group] = [None] * len(claims)
        for y in sorted({c[0] for c in claims}):
            at = [i for i, c in enumerate(claims) if c[0] == y]
            for start in range(0, len(at), 1000):
                part, people = at[start:start + 1000], {}
                for i in part:
                    person = {}
                    for k, variable in NAMES.items():
                        if name == "main" and k == "paid_entered":
                            continue  # main has no such input
                        given = {}
                        for year, x in claims[i][1].items():
                            v = x.get(k)
                            if v is None or (k == "day" and v == 0):
                                continue  # left blank
                            given[year] = v / 100 if k in MONEY else v
                        if given:
                            person[variable] = given
                    people[f"p{i}"] = person
                if "somebody else" in group:
                    people["else"] = {NAMES[k]: {y - 1: v, y: v} for k, v in dict(h=9000, s=8000, b=25000, weeks=2, was_paid=True, covered=7000).items()}
                builder = SimulationBuilder()
                builder.set_default_period(y)
                simulation = builder.build_from_dict(system, {"people": people, "households": {"household": {"members": list(people), "state_code": {y - 1: "MT", y: "MT"}}}})
                for i, amount in zip(part, simulation.calculate("mt_ui", y)):
                    amounts[group][i] = float(amount)
        print("Montana", name, group, len(claims), "claims", flush=True)
    json.dump(amounts, open(TMP / f"montana-{name}.json", "w"))


if sys.argv[1] == "worker":
    worker(*sys.argv[2:])
    sys.exit()

CORE = sys.argv[1]
sys.path[:0] = [str(CLAIMS)]
import calc, calc_g, own, rules, count_now  # the hand calculations of the rounds before
from count_left import without_pay
from make_probe import shape

NEW = [False]  # this round's rules
falls = lambda e, y: y - 1 in e and e[y]["day"] < 0 and e[y - 1]["day"] == 0 and 0 < (e[y]["covered"] or 0) < (e[y - 1]["covered"] or 0)
paid_before = lambda e, y: NEW[0] and y - 1 in e and e[y]["day"] < 0 and e[y - 1]["day"] == 0 and (e[y - 1].get("paid_entered") or 0) > 0
other_claim = lambda e, y: falls(e, y) or paid_before(e, y)
plain_calc, plain_g, plain_rules = calc.last_year_of_claim, calc_g.last_year_of_claim, rules.one_claim
calc.last_year_of_claim = lambda e, y, cap: None if other_claim(e, y) else plain_calc(e, y, cap)
calc_g.last_year_of_claim = lambda e, y, cap: None if other_claim(e, y) else plain_g(e, y, cap)
rules.one_claim = lambda e, y, version: False if version == "final" and other_claim(e, y) else plain_rules(e, y, version)
SOMEBODY = [False]


def shaped(e, y, new):
    """The entries as the rule reads them: whether last year's pay since the earlier paid year is left out (None) or zero, and blank weeks next to somebody else's."""
    l = e.get(y - 1)
    if l is None:
        return e
    l = dict(l)
    if l["weeks"] is None and SOMEBODY[0]:
        l["weeks"] = 0
    if new and l["was_paid"] and not l["covered"]:
        l["covered"] = None
    if not new and l["covered"] is None and SOMEBODY[0]:
        l["covered"] = 0
    return {**e, y - 1: l}


def hands(e, y, new):
    """The rule's amount before this round or now, by two calculations."""
    NEW[0] = new
    e = shaped(e, y, new)
    one = calc.benefit(e, y, True) / 2
    l = e.get(y - 1)
    blank = l is not None and (l["covered"] is None or l["weeks"] is None)
    return one, calc_g.benefit(e, y, "pay") / 2 if blank else float(rules.model(e, y, "final"))


row = lambda f: [(r[0], {int(q): dict(x) for q, x in r[1].items()}, r[2], r[4] if len(r) > 4 else "all") for r in json.load(open(CLAIMS / f))]
A, B = row("r6451.json"), row("r13452.json")
def sample(claims, n, seed):
    return random.Random(seed).sample(claims, n)


full = [(*c, "one week last year" if c[1][c[0] - 1]["weeks"] == 1 else "more weeks last year" if c[1][c[0] - 1]["weeks"] else "no week last year") for c in without_pay(shape(A, B))]
left = sample(full, 2000, 3)
G = {"2,000 of the earlier claims": [(*c[:3], "all") for c in sample(A, 1000, 1) + sample(B, 1000, 2)],
     "last year's pay since left out, next to somebody else's": left, "last year's pay since left out by everyone": left}
R1, zero, no_week, weeks_left = random.Random(1226), [], [], []
for y, e, law in sample(shape(A, B), len(shape(A, B)), 4):
    l = e[y - 1]
    if l["was_paid"] and l["weeks"] == 0 and len(zero) < 1000:  # no week counted by January 1. These users enter weeks before they had earned anything, with zero pay
        room = max((dt.date(y, 1, 1) - calc.start_of(e[y], y)).days // 7, 0)
        if room:
            zero.append((y, {**e, y - 1: dict(l, covered=0, weeks=min(R1.choice([1, 1, 2, 3, 8, 13]), room))}, law, "zero pay"))
    if l["weeks"] and len(weeks_left) < 1000:
        weeks_left.append((y, {**e, y - 1: dict(l, weeks=None)}, law, "weeks left out"))
    if l["weeks"] == 0 and len(no_week) < 1000:
        no_week.append((y, {**e, y - 1: dict(l, weeks=None)}, law, "truly no week"))
G["zero pay by January 1, but weeks entered, next to somebody else's"] = zero


def pay_draws(want, seed):
    """Claims from the year before after a paid year, last year entered with its day blank, and pay since the earlier paid year above zero in both years, but not the same.
    Half: last year holds the same claim, and pay was earned since. Half: it holds an older claim with the same wages and its own pay since the paid year before that."""
    source = (CLAIMS / "draw.py").read_text().split("claims = [draw()")[0].replace("return dict(year=year,", "return dict(raw=c, year=year,")
    argv, sys.argv = sys.argv, ["x", "1"]
    g = {"__name__": "d", "__file__": str(CLAIMS / "draw.py")}
    exec(compile(source, "draw", "exec"), g)
    sys.argv = argv
    R = g["R"]
    R.seed(seed)
    out, have = [], collections.Counter()
    while min(have["same"], have["older"]) < want // 2:
        c = g["draw"]()
        y, e = c["year"], c["entries"]
        x = e[y]
        if not c["paid_before"] or not c["kind"].endswith("earlier") or x["day"] >= 0 or x["paid_entered"] is not None:
            continue
        w, _, need = rules.terms(x["h"], x["s"], x["b"], dt.date.fromisoformat(c["start"]))
        if w and c["served"] is None and x["weeks"] and x["covered"] >= need and rules.a_week(w, x["earned"]) is not None:
            continue  # weeks before the claimant had earned enough
        if c["last"] == "same claim":
            which = "same"
            e[y - 1]["day"] = 0
        else:
            which = "older"
            before = max((dt.date.fromisoformat(c["start"]) - dt.date(y - 1, 1, 1)).days // 7, 0)
            e[y - 1] = dict(x, weeks=min(R.choice([1, 2, 3, 4, 8, 12, 16, 20, 24]), before), earned=0, day=0, was_paid=True, covered=int((need or 300000) * R.uniform(1, 4)), income=0, paid_entered=None)
        if not (x["covered"] > 0 < e[y - 1]["covered"] != x["covered"]) or have[which] >= want // 2:
            continue
        have[which] += 1
        raw = c["raw"]
        for other in (calc.statute(raw).get(y, 0) / 2, float(own.law_weeks(raw).get(y, 0))):
            LAWS["other laws"] += abs(other - c["law"]) > 0.005
        if which == "same":
            assert x["covered"] > e[y - 1]["covered"]
            kind = "same claim, more pay since this year" + ("" if plain_calc(e, y, True) is not None else ", other entries don't fit")
        else:
            kind = "older claim, " + ("less" if falls(e, y) else "more") + " pay since this year" + ("" if plain_calc(e, y, True) is not None else ", weeks don't fit")
        out.append((y, {q: dict(v) for q, v in e.items()}, c["law"], kind))
    return out


LAWS = collections.Counter()
older, same = [], []
for y, e, law, kind in pay_draws(9000, 20261227):  # F1: an older claim with the same wages that was paid before last January 1
    l, x = e[y - 1], e[y]
    if kind.startswith("same claim"):
        if len(same) < 500:
            same.append((y, {**e, y - 1: dict(l, paid_entered=R1.choice([0, None]))}, law, "same claim"))
        continue
    room = (dt.date(y - 1, 1, 1) - (calc.start_of(x, y) - dt.timedelta(364))).days // 7 - 1
    if room < 1 or "don't fit" in kind or len(older) >= 1000:
        continue
    w = rules.terms(l["h"], l["s"], l["b"], calc.start_of(x, y) - dt.timedelta(364))[0]
    if w:
        older.append((y, {**e, y - 1: dict(l, covered=R1.choice([x["covered"], int(x["covered"] * R1.uniform(.3, 1)) or 1]), paid_entered=min(R1.choice([1, 2, 4, 8]), room) * w * 100)}, law, "older claim"))
G["older claims with a payment before last year"] = older
G["the same claim, zero or nothing entered as paid before last year"] = same
G["not on the list: last year's weeks left out next to somebody else's"] = weeks_left
G["not on the list: last year's weeks truly zero, next to somebody else's"] = no_week
print("Montana: laws by the other two calculations that differ in the drawn claims:", LAWS["other laws"])
pickle.dump({g: [(y, e) for y, e, *_ in claims] for g, claims in G.items()}, open(TMP / "montana.pkl", "wb"))
running = [subprocess.Popen([sys.executable, "-I", "-B", __file__, "worker", f"/w/{n}-tree", CORE, n]) for n in ("now", "main")]
assert not [p for p in running if p.wait()], "a worker failed"
now, main = (json.load(open(TMP / f"montana-{n}.json")) for n in ("now", "main"))
near = lambda a, b: abs(a - b) < 0.005


def tally(rows):
    t, most, low, high = collections.Counter(claims=len(rows)), 0, 0, 0
    for law, new, old in rows:
        t["both" if near(old, law) and near(new, law) else "only now" if near(new, law) else "only main" if near(old, law) else "neither"] += 1
        far = abs(new - law) - abs(old - law)
        t["further"] += far > 0.005
        t["nearer"] += far < -0.005
        most, low, high = max(most, far), max(low, law - new), max(high, new - law)
    return " | ".join(f"{k} {t[k]}" for k in ("claims", "both", "only now", "only main", "neither", "further", "nearer")) + f" | most further {most:.2f} | too low by {low:.2f}, too high by {high:.2f}"


for g, claims in G.items():
    kinds, wrong, losers, before = collections.defaultdict(list), collections.Counter(), [], []
    SOMEBODY[0] = "somebody else" in g
    for (y, e, law, kind), new, old in zip(claims, now[g], main[g]):
        a, b = hands(e, y, True)
        wrong["now, model and hand rule"] += not near(new, a)
        wrong["now, model and second hand rule"] += not near(new, b)
        wrong["main, model and hand rule"] += not near(old, calc.january(e, y) / 2)
        was = hands(e, y, False)[0]
        before.append((law, was, old))
        wrong["moved in this round"] += not near(new, was)
        wrong["right then, not now"] += near(was, law) and not near(new, law)
        wrong["right now, not then"] += near(new, law) and not near(was, law)
        kinds[kind].append((law, new, old))
        far = abs(new - law) - abs(old - law)
        if far > 0.005:
            losers.append((round(far, 2), "law", law, "now", new, "main", old, kind, y, {q: {k: v for k, v in x.items() if k in ("h", "s", "b", "weeks", "earned", "day", "covered", "paid_entered")} for q, x in e.items()}))
    print(f"## Montana: {g}\n   now    {tally([r for rows in kinds.values() for r in rows])}\n   before {tally(before)}\n   differ {dict(wrong)}")
    if len(kinds) > 1:
        for k in sorted(kinds):
            print(f"   {k}: {tally(kinds[k])}")
    for r in sorted(losers, key=lambda r: -r[0])[:3]:
        print("   further:", r)
a, b = "last year's pay since left out, next to somebody else's", "last year's pay since left out by everyone"
print("the same claims alone and next to somebody else's pay: amounts that differ now", sum(not near(p, q) for p, q in zip(now[a], now[b])), "of", len(now[a]))
