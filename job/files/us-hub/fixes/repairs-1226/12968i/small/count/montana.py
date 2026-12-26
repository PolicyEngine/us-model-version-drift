"""On a GitHub runner, after count_remote.py: Montana's made-up claims through the model on main and on the new commit, against the law. Counts and a few losers."""
import collections, datetime as dt, json, os, pathlib, pickle, subprocess, sys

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

FALL = [False]  # the new rule: less pay since the earlier paid year than last year, both above zero, and last year's day blank
falls = lambda e, y: y - 1 in e and e[y]["day"] < 0 and e[y - 1]["day"] == 0 and 0 < (e[y]["covered"] or 0) < (e[y - 1]["covered"] or 0)
plain_calc, plain_rules = calc.last_year_of_claim, rules.one_claim
calc.last_year_of_claim = lambda e, y, cap: None if FALL[0] and falls(e, y) else plain_calc(e, y, cap)
rules.one_claim = lambda e, y, version: False if FALL[0] and version == "final" and falls(e, y) else plain_rules(e, y, version)

row = lambda f: [(r[0], {int(q): dict(x) for q, x in r[1].items()}, r[2], r[4] if len(r) > 4 else "all") for r in json.load(open(CLAIMS / f))]
A, B = row("r6451.json"), row("r13452.json")
G = {"6,451 claims": A, "13,452 with a blank day": B, "8,075 with last year's pay since left out": [(*c, "all") for c in without_pay(shape(A, B))]}
for mode, title in (("same", "older claims with the same wages, 2, 4 or 8 weeks"), ("long", "older claims with the same wages, 4 to 24 weeks")):
    claims, kinds = count_now.draws(mode)
    G[title] = [(*c, k + (", but less pay since this year" if k == "older claim, fits one claim" and falls(c[1], c[0]) else "")) for c, k in zip(claims, kinds)]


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
G["2,000 with other pay since the earlier paid year"] = pay_draws(2000, 20261227)
print("Montana: laws by the other two calculations that differ in the last group:", LAWS["other laws"])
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
    other = (lambda e, y: calc_g.benefit(e, y, "pay") / 2) if "left out" in g else (lambda e, y: float(rules.model(e, y, "final")))
    for (y, e, law, kind), new, old in zip(claims, now[g], main[g]):
        FALL[0] = True
        wrong["now, model and hand rule"] += not near(new, calc.benefit(e, y, True) / 2)
        wrong["now, model and second hand rule"] += not near(new, other(e, y))
        wrong["main, model and hand rule"] += not near(old, calc.january(e, y) / 2)
        FALL[0] = False
        was = calc.benefit(e, y, True) / 2
        before.append((law, was, old))
        wrong["moved since e09908b7"] += not near(new, was)
        wrong["right then, not now"] += near(was, law) and not near(new, law)
        wrong["right now, not then"] += near(new, law) and not near(was, law)
        kinds[kind].append((law, new, old))
        far = abs(new - law) - abs(old - law)
        if far > 0.005:
            losers.append((round(far, 2), "law", law, "now", new, "main", old, kind, y, {q: {k: v for k, v in x.items() if k in ("h", "s", "b", "weeks", "earned", "day", "covered")} for q, x in e.items()}))
    print(f"## Montana: {g}\n   now    {tally([r for rows in kinds.values() for r in rows])}\n   e09908b7 {tally(before)}\n   differ {dict(wrong)}")
    if len(kinds) > 1:
        for k in sorted(kinds):
            print(f"   {k}: {tally(kinds[k])}")
    for r in sorted(losers, key=lambda r: -r[0])[:3]:
        print("   further:", r)
