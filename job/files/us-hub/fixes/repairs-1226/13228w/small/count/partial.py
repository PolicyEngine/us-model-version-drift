"""On a GitHub runner: made-up Kansas claims whose wages of last year are left out and whose earnings of last year are entered, and the earlier claims (3,587, 3,400, 500 and 57,724). The model's ks_ui on main and on the new commit against the law, worked out by hand rules apart from the model. Prints counts and a few losers."""
import collections, datetime as dt, json, math, os, pathlib, pickle, random, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent
ROUND = HERE.parents[2] / "12969u/small"
CLAIMS, CHECK = ROUND / "claims", ROUND / "check"
F = pathlib.Path(os.environ["PROBEDIR"])
TMP = pathlib.Path("/w/count-tmp/partial")
word = lambda n: (F / n).read_text().split()[0]
NAMES = dict(h="ks_ui_high_quarter_wages", t="ks_ui_base_period_wages", q="ks_ui_quarters_with_wages", lh="ks_ui_high_quarter_wages_after_removal", lt="ks_ui_base_period_wages_after_removal", lq="ks_ui_quarters_with_wages_after_removal",
             prior="unemployment_insurance_has_prior_benefit_year", received="unemployment_insurance_received_in_prior_benefit_year", insured="unemployment_insurance_insured_wages_since_prior_benefit_year",
             weeks="weeks_unemployed", earned="ks_ui_gross_weekly_earnings", day="unemployment_insurance_benefit_year_start_day")
MONEY = {"h", "t", "lh", "lt", "insured", "earned"}


def worker(tree, core, name):
    """The model's ks_ui for every claim, with the checkout at `tree`."""
    sys.path[:0] = [core, tree]
    os.chdir(tree)
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us import CountryTaxBenefitSystem
    import policyengine_us
    assert policyengine_us.__file__.startswith(tree), policyengine_us.__file__
    system = CountryTaxBenefitSystem()
    amounts = {}
    for group, claims in pickle.load(open(TMP / "claims.pkl", "rb")).items():
        amounts[group] = [None] * len(claims)
        for y in sorted({c["y"] for c in claims}):
            at = [i for i, c in enumerate(claims) if c["y"] == y]
            size = 1 if "one by one" in group else 1000
            for start in range(0, len(at), size):
                part = at[start:start + size]
                people = {}
                for i in part:
                    e, person = claims[i]["e"], {}
                    for k, variable in NAMES.items():
                        given = {}
                        for year in e:
                            v = e[year][k]
                            gives = e[year].get("gives")
                            if v is None or (k == "day" and v == 0) or (gives is None and e[year].get("typed") is not None and k != "day") or (gives is not None and k not in gives):
                                continue  # left blank
                            given[year] = v / 100 if k in MONEY else v
                        if given:
                            person[variable] = given
                    if y - 1 in e and e[y - 1].get("typed") is not None:
                        person["ks_ui"] = {y - 1: e[y - 1]["typed"] / 100}
                    if name != "main":
                        paid = {year: e[year]["paid_entered"] / 100 for year in e if e[year].get("paid_entered") is not None}
                        if paid:
                            person["ks_ui_benefits_already_paid_reported"] = paid
                    people[f"p{i}"] = person
                if "somebody else" in group:
                    people["else"] = {NAMES[k]: {y - 1: v, y: v} for k, v in dict(h=9000, t=20000, q=3, insured=7000, weeks=2).items()}
                builder = SimulationBuilder()
                builder.set_default_period(y)
                simulation = builder.build_from_dict(system, {"people": people, "households": {"household": {"members": list(people), "state_code": {y - 1: "KS", y: "KS"}}}})
                for i, amount in zip(part, simulation.calculate("ks_ui", y)):
                    amounts[group][i] = float(amount)
        print(name, group, len(claims), "claims", flush=True)
    json.dump(amounts, open(TMP / f"{name}.json", "w"))


if len(sys.argv) > 1 and sys.argv[1] == "worker":
    worker(*sys.argv[2:])
    sys.exit()

CORE = sys.argv[1]
TMP.mkdir(exist_ok=True)

sys.dont_write_bytecode = True
sys.path[:0] = [str(CLAIMS), str(CHECK), str(HERE)]
# This round's rule by hand: without last year's wages, a week paid the claim's own weekly amount less last year's earnings.
text = (CLAIMS / "rules.py").read_text()
line = """            before = max(before, ceil(F(took) / (last["pay"] or z["w"])) + last["weeks_before"])\n"""
assert text.count(line) == 1
text = text.replace(line, line + """            entry = e[y - 1]; week = a_week(z["w"], entry["earned"])
            if version == "final" and not last["pay"] and week: before = ceil(F(already) / week)
            if version == "final" and entry["weeks"]: before = min(before, max(entry["weeks"] - 1, ceil(F(already) / z["w"])))
""")
(TMP / "rules.py").write_text(text)
sys.path.insert(0, str(TMP))
import rules, omit, blank_day  # the builder's hand rules and draws
import count as other  # the check's own calculation of the law and of main
import newrule  # this round's rule by hand

NEW, R0 = [True], random.Random(1226)  # NEW: this round's two rules
plain = rules.fits


def fits(last, this, version):
    """The rule with the limit on last year's weeks."""
    if version != "final":
        return plain(last, this, version)
    if NEW[0] and (last.get("paid_entered") or 0) > 0:
        return False
    only_paid = (last.get("typed") or 0) > 0 and last["h"] == 0 and not (this["prior"] or this["received"])
    return only_paid or (plain(last, this, version) and (last["weeks"] or 0) <= math.ceil(min(-this["day"], 366) / 7))


rules.fits = fits


def hand(e, y):
    """The amount that the rule gives now, as in count_remote.py. An amount entered for this year as already paid still counts, with last year's weeks if they and the day are entered."""
    asked = newrule.look(rules, e, y)
    if asked:
        return asked[1]
    last, this = e.get(y - 1), e[y]
    if last and (not last["day"] or not last["weeks"] and (not last.get("typed") or last["earned"] > 0)):
        return float(rules.model({y: this}, y, "final"))
    if last and this["day"] < 0 and this["insured"] > 0 >= last["insured"]:
        a, b = rules.first_day(e, y), rules.first_day(e, y - 1)
        if abs((a - b).days) < 364 and a >= dt.date(y - 1, 1, 1):  # one claim: last year takes this year's history
            e = {**e, y - 1: {**last, **{k: this[k] for k in ("prior", "received", "insured", "lh", "lt", "lq")}}}
    return float(rules.model(e, y, "final"))


SOMEBODY = [False]
OLD = []
for d in json.load(open(CLAIMS / "claims.json")):
    c = d["c"]
    c["start"] = dt.date.fromisoformat(c["start"])
    c["out"] = {int(k): tuple(v) for k, v in c["out"].items()}
    d["e"] = {int(k): v for k, v in d["e"].items()}
    OLD.append(d)
assert rules.__file__ == str(TMP / "rules.py"), rules.__file__


def by_week(c, y, last_earned):
    """The law with each of last year's weeks out of work at its own earnings (cents). Returns what each year paid."""
    z = rules.terms(c, c["start"])
    waited, got, n, paid = False, 0, 0, {y - 1: 0, y: 0}
    for year, earned in [(y - 1, x) for x in last_earned] + [(y, c["out"][y][1])] * c["out"][y][0]:
        worth = rules.a_week(z["w"], earned) if z["ok"] else 0
        if not worth:
            continue
        if not waited:
            waited = True
            continue
        if n == 16 or got == z["most"]:
            continue
        now = min(worth, z["most"] - got)
        got, n = got + now, n + 1
        paid[year] += now
    return paid


LAST = ("weeks", "earned", "day")
HISTORY = ("prior", "received", "insured")
R = random.Random(13228)


def without_wages(d, how, last_earned=None, wages=False):
    """The claim with last year's wages left out. how: ks_ui (last year's benefit entered) or reported (the amount in ks_ui_benefits_already_paid_reported this year)."""
    y, c = d["y"], d["c"]
    weeks, earned = c["out"][y - 1]
    paid = by_week(c, y, last_earned or [earned] * weeks)
    assert last_earned or (paid[y - 1], paid[y]) == (rules.law(c)[0][y - 1], rules.law(c)[0][y])
    last = dict(d["e"][y - 1]) if wages else {**d["e"][y - 1], **{k: 0 for k in ("h", "t", "q", "lh", "lt", "lq")}}
    gives = LAST + (("h", "t", "q", "lh", "lt", "lq") if wages else ())
    if not wages and R.random() < 0.5:  # half of them leave the claim history of last year out too
        last.update(prior=False, received=False, insured=0)
    else:
        gives += HISTORY
    this = dict(d["e"][y], paid_entered=None)
    if how == "ks_ui":
        last["typed"] = paid[y - 1] * 100
    else:
        this["paid_entered"] = paid[y - 1] * 100
    return {**d, "e": {y - 1: {**last, "gives": gives}, y: this}, "law": paid[y], "what": how, "paid": paid[y - 1], "mixed": bool(last_earned)}


def also_without(d, *names):
    """The same claim with more of last year's entries left out."""
    y = d["y"]
    last = {**d["e"][y - 1], **{k: None if k == "weeks" else 0 for k in names}}
    last["gives"] = tuple(k for k in last["gives"] if k not in names)
    return {**d, "e": {**d["e"], y - 1: last}}


drawn = [d for d in omit.omit_draws(60000, 20261601, "none")]
own = lambda d: rules.terms(d["c"], d["c"]["start"])["w"]
partly = [d for d in drawn if d["c"]["out"][d["y"] - 1][1] > 0]
paid_part = [d for d in partly if rules.law(d["c"])[0][d["y"] - 1] > 0]
print("drawn", len(drawn), "| with earnings last year", len(partly), "| and a payment last year", len(paid_part))
some = lambda a, b, how: [without_wages(d, how) for d in paid_part[a:b]]
G = {"no wages last year, its benefit in ks_ui": some(0, 1500, "ks_ui"), "no wages last year, the amount reported": some(1500, 3000, "reported")}
nothing = [d for d in partly if rules.law(d["c"])[0][d["y"] - 1] == 0 and d["c"]["out"][d["y"] - 1][0] > 0][:800]
G["no wages last year, weeks and earnings but no payment"] = [without_wages(d, ("ks_ui", "reported")[i % 2]) for i, d in enumerate(nothing)]
G["no wages last year, ks_ui, no weeks entered"] = [also_without(d, "weeks") for d in some(0, 600, "ks_ui")]
G["no wages last year, ks_ui, start day blank"] = [also_without(d, "day") for d in some(600, 1200, "ks_ui")]
G["for information: amount reported, no weeks entered last year"] = [also_without(d, "weeks") for d in some(1500, 2100, "reported")]
G["for information: amount reported, start day of last year blank"] = [also_without(d, "day") for d in some(2100, 2700, "reported")]
full = [d for d in drawn if d["c"]["out"][d["y"] - 1][1] == 0 and rules.law(d["c"])[0][d["y"] - 1] > 0][:1000]
G["must not move: full weeks, no earnings last year"] = [also_without(without_wages(d, ("ks_ui", "reported")[i % 2]), "earned") for i, d in enumerate(full)]
mixed = []
for i, d in enumerate(paid_part[3000:]):  # some of last year's weeks without earnings, the rest with the entered earnings
    weeks, earned = d["c"]["out"][d["y"] - 1]
    if weeks < 3 or len(mixed) == 800:
        continue
    k = R.randrange(1, weeks)
    mixed.append(without_wages(d, ("ks_ui", "reported")[i % 2], R.sample([0] * k + [earned] * (weeks - k), weeks)))
G["full and partial weeks last year, the partial weeks' earnings entered"] = mixed
def mix(want, how, wages):
    """Claims with full and partial weeks last year, every entry there."""
    out = []
    for d in R.sample(paid_part, len(paid_part)):
        weeks, earned = d["c"]["out"][d["y"] - 1]
        if weeks >= 3 and len(out) < want:
            k = R.randrange(1, weeks)
            out.append(without_wages(d, how, R.sample([0] * k + [earned] * (weeks - k), weeks), wages))
    return out
for how in ("ks_ui", "reported"):
    G[f"full and partial weeks, {how}, wages and weeks entered"] = mix(1000, how, True)
    G[f"full and partial weeks, {how}, weeks entered, no wages"] = mix(1000, how, False)
    G[f"full and partial weeks, {how}, wages entered, no weeks"] = [also_without(d, "weeks") for d in mix(1000, how, True)]
    G[f"full and partial weeks, {how}, no wages, no weeks"] = [also_without(d, "weeks") for d in mix(1000, how, False)]
G["full weeks, ks_ui, no earnings, no weeks"] = [also_without(without_wages(d, "ks_ui"), "earned", "weeks") for d in full]
G["partial weeks, ks_ui, weeks and earnings left out"] = [also_without(d, "earned", "weeks") for d in some(3000, 4000, "ks_ui")]
# This round: an amount entered as paid, last year's start day and weekly earnings entered, its weeks out of work left out. 1,000 claims with all weeks at the reduced amount, 1,000 with full and reduced weeks together; half of each with last year's wages.
def last_payments(d, last_earned):
    """What each paid week of last year paid, before the maximum benefit cuts the last one: the weeks that count, less the waiting week, at most 16."""
    return [p for p in (rules.a_week(own(d), x) for x in last_earned) if p][1:17]


R1, open_weeks = random.Random(13230), {}
for d in omit.omit_draws(60000, 20261701, "none"):
    weeks, earned = d["c"]["out"][d["y"] - 1]
    if not 0 < rules.a_week(own(d), earned) < own(d) or rules.law(d["c"])[0][d["y"] - 1] <= 0:
        continue
    together = weeks >= 3 and R1.random() < 0.6
    week_by_week = [earned] * weeks
    if together:
        k = R1.randrange(1, weeks)
        week_by_week = R1.sample([0] * k + [earned] * (weeks - k), weeks)
        if len(set(last_payments(d, week_by_week))) != 2:
            continue
    for wages in ((True, False) if R1.random() < 0.5 else (False, True)):
        part = open_weeks.setdefault(("full and reduced" if together else "reduced", wages), [])
        if len(part) < 500:
            made = without_wages(d, "reported", week_by_week, wages)
            assert together or made["law"] == d["law"], "two calculations of the law"
            part.append({**made, "part": ("full and reduced weeks" if together else "all weeks reduced") + (", last year's wages entered" if wages else ", no wages")})
            break
assert len(open_weeks) == 4 and all(len(part) == 500 for part in open_weeks.values()), {k: len(v) for k, v in open_weeks.items()}
whole = [d for k in sorted(open_weeks) for d in open_weeks[k]]
WEEKS_OUT = "this round: amount, start day and earnings, weeks left out"
G[WEEKS_OUT] = [also_without(d, "weeks") for d in whole]
G["this round: the same, next to somebody else's weeks"] = G[WEEKS_OUT]
G["this round: the same with the weeks entered"] = whole
SAMPLE = [(g, i) for g in G for i in random.Random(78).sample(range(len(G[g])), min(20, len(G[g])))]
G["20 of every group, one by one"] = [G[g][i] for g, i in SAMPLE]
pickle.dump({g: [dict(e=d["e"], y=d["y"]) for d in claims] for g, claims in G.items()}, open(TMP / "claims.pkl", "wb"))
for n in ("now", "was", "main"):  # one tree at a time
    assert not subprocess.run([sys.executable, "-I", "-B", __file__, "worker", f"/w/{n}-tree", CORE, n]).returncode, "a worker failed"
now, was_, main = (json.load(open(TMP / f"{n}.json")) for n in ("now", "was", "main"))

KEY = ("h", "t", "q", "prior", "received", "insured")
near = lambda a, b: abs(a - b) < 0.005


def tally(rows):
    t = collections.Counter(claims=len(rows))
    most = 0
    for law, new, old in rows:
        t["both" if near(old, law) and near(new, law) else "only now" if near(new, law) else "only main" if near(old, law) else "neither"] += 1
        far = abs(new - law) - abs(old - law)
        t["further"] += far > 0.005
        t["nearer"] += far < -0.005
        most = max(most, far)
    return " | ".join(f"{k} {t[k]}" for k in ("claims", "both", "only now", "only main", "neither", "further", "nearer")) + f" | most further {most:.2f}"


def kind(d):
    if "older" not in d or "what" in d or d["e"][d["y"] - 1].get("paid_entered") is not None:
        return d.get("part", "all")
    last, this = d["e"][d["y"] - 1], d["e"][d["y"]]
    fit = "weeks fit" if (last["weeks"] or 0) <= math.ceil(-this["day"] / 7) else "weeks don't fit"
    if not d["older"]:
        return "same claim, " + fit
    if any(last[k] != this[k] for k in "htq"):
        return "older claim, other wages"
    if d.get("source") == "same wages" and 0 < this["insured"] < last["insured"]:
        return "older claim, same wages, less pay since this year"
    return "older claim, " + ("same wages, other history" if any(last[k] != this[k] for k in KEY) else "same entries, " + fit)


for g, claims in G.items():
    kinds, wrong, losers = collections.defaultdict(list), collections.Counter(), []
    before, most_over, most_under = [], 0, 0
    SOMEBODY[0] = "somebody else" in g
    for d, new, was, old in zip(claims, now[g], was_[g], main[g]):
        y, e, law = d["y"], d["e"], float(d["law"])
        if not d.get("mixed"):
            wrong["law, two calculations"] += not near(law, float(other.law(d["c"])[y]))
        wrong["now, model and hand rule"] += not near(new, hand(e, y))
        wrong["main, model and hand rule"] += not near(old, float(rules.model(e, y, "main")))
        before.append((law, was, old))
        wrong["moved in this round"] += not near(new, was)
        wrong["right then, not now"] += near(was, law) and not near(new, law)
        wrong["right now, not then"] += near(new, law) and not near(was, law)
        kinds[kind(d)].append((law, new, old))
        most_over, most_under = max(most_over, new - law), max(most_under, law - new)
        far = abs(new - law) - abs(old - law)
        if far > 0.005:
            losers.append((far, law, new, old, kind(d), str(d["c"]["start"]), {k: v for k, v in e[y - 1].items() if k in ("h", "t", "weeks", "earned", "insured", "typed")}, e[y]["weeks"], e[y]["insured"]))
    print(f"## {g}\n   now    {tally([r for rows in kinds.values() for r in rows])}\n   before {tally(before)}\n   differ {dict(wrong)} | most over the law {most_over:.2f}, under it {most_under:.2f} | fewest-week limit below main's amount {sum(new < old - 0.005 for new, old in zip(now[g], main[g]))}")
    if len(kinds) > 1:
        for k in sorted(kinds):
            print(f"   {k}: {tally(kinds[k])}")
        one = [r for k, rows in kinds.items() if k in ("same claim, weeks fit", "older claim, same entries, weeks fit") for r in rows]
        print("   entries fit one claim:", tally(one))
        print("   the others:", tally([r for k, rows in kinds.items() if k not in ("same claim, weeks fit", "older claim, same entries, weeks fit") for r in rows]))
    for row in sorted(losers, key=lambda r: -r[0])[:40 if g.startswith("this round") else 3]:
        print("   further:", row)
print("this round: amounts that differ next to somebody else's weeks", sum(not near(p, q) for p, q in zip(now[WEEKS_OUT], now["this round: the same, next to somebody else's weeks"])), "of", len(whole))
print("this round: amount, start day and earnings, ways to pay it", collections.Counter(min(5, sum((d["paid"] - a * own(d)) % rules.a_week(own(d), d["e"][d["y"] - 1]["earned"]) == 0 for a in range(d["paid"] // own(d) + 1))) for d in whole))
at = now["20 of every group, one by one"]
print("Kansas without wages, 20 of every group: amounts that differ alone and in the group", sum(not near(at[n], now[g][i]) for n, (g, i) in enumerate(SAMPLE)), "of", len(SAMPLE), [(g, i) for n, (g, i) in enumerate(SAMPLE) if not near(at[n], now[g][i])][:10])
print("PARTIAL DONE")
