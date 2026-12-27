"""On a GitHub runner: 2,000 made-up Kansas claims with an amount entered as already paid, last year's start day blank and part-time pay in some weeks of last year. For half of them last year's entries are this claim's, for half an earlier claim's. The model's ks_ui now, at the commit before and on main against the law. Prints counts and at most 200 losers."""
import collections, datetime as dt, json, math, os, pathlib, pickle, random, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent
ROUND = HERE.parents[2] / "12969u/small"
CLAIMS, CHECK = ROUND / "claims", ROUND / "check"
F = pathlib.Path(os.environ["PROBEDIR"])
TMP = pathlib.Path("/w/count-tmp/reported")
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



R = random.Random(13229)
WAGES = ("h", "t", "q", "lh", "lt", "lq")
ALL = ("weeks", "earned", "day", "prior", "received", "insured")


def entry(c, d, last, last_earned, what, wages=True):
    """A claim c with the entries `last` for last year, its day blank, and the amount that c was paid last year."""
    y = d["y"]
    paid = by_week(c, y, last_earned)
    last = dict(last, day=0, paid_entered=None, gives=ALL + WAGES)
    if not wages:
        last.update({k: 0 for k in WAGES}, gives=ALL)
    return dict(c=c, y=y, e={y - 1: last, y: dict(d["e"][y], paid_entered=paid[y - 1] * 100)}, law=paid[y], paid=paid[y - 1], what=what, settled_day=d["settled"][y - 1]["day"])


def this_claims(n, seed, mixed):
    """Last year's entries are this claim's. mixed: some of its weeks paid the full amount. Every second one leaves last year's wages out."""
    out = []
    while len(out) < n:
        for d in omit.omit_draws(20000, seed, "none"):
            c, y = d["c"], d["y"]
            weeks, earned = c["out"][y - 1]
            if not earned or rules.law(c)[0][y - 1] <= 0 or weeks < (3 if mixed else 2) or len(out) == n:
                continue
            k = R.randrange(1, weeks) if mixed else 0
            out.append(entry(c, d, d["e"][y - 1], R.sample([0] * k + [earned] * (weeks - k), weeks), "this claim, " + ("full and partial weeks" if mixed else "partial weeks only"), wages=len(out) % 2 == 0))
        seed += 1
    return out


def earlier_claims(n, seed, same):
    """Last year's entries are those of the claim before, with its weeks and its weekly earnings."""
    out = []
    while len(out) < n:
        for d in blank_day.blank_draws(20000, seed, same):
            c, y = d["c"], d["y"]
            last = d["e"][y - 1]
            weeks, earned = c["out"][y - 1]
            if not d["older"] or not last["earned"] or not last["weeks"] or len(out) == n:
                continue
            k = R.randrange(0, weeks) if earned and weeks else weeks
            made = entry(c, d, last, R.sample([0] * k + [earned] * (weeks - k), weeks), "an earlier claim, " + ("the same wages" if same else "other wages"))
            if made["paid"] > 0:
                out.append(made)
        seed += 1
    return out


def more(d, **change):
    """The same claim with other entries for last year."""
    return {**d, "e": {**d["e"], d["y"] - 1: {**d["e"][d["y"] - 1], **change}}}


G = {"this claim, partial weeks only": this_claims(500, 20262001, False), "this claim, full and partial weeks": this_claims(500, 20262101, True),
     "an earlier claim, the same wages": earlier_claims(500, 20262201, True), "an earlier claim, other wages": earlier_claims(500, 20262301, False)}
first = [d for claims in G.values() for d in claims]
G["for information: last year's start day entered, this claim"] = [more(d, day=d["settled_day"]) for d in first[:1000]]
G["for information: last year's start day entered, an earlier claim"] = [more(d, day=d["settled_day"]) for d in first[1000:]]
G["for information: this claim without last year's weeks"] = [more(d, weeks=None, gives=tuple(k for k in d["e"][d["y"] - 1]["gives"] if k != "weeks")) for d in first[:1000]]
G["for information: this claim, one dollar more entered"] = [{**d, "e": {**d["e"], d["y"]: {**d["e"][d["y"]], "paid_entered": d["e"][d["y"]]["paid_entered"] + 100}}} for d in first[:500]]
SAMPLE = [(g, i) for g in list(G) for i in random.Random(79).sample(range(len(G[g])), 25)]
G["25 of every group, one by one"] = [G[g][i] for g, i in SAMPLE]
pickle.dump({g: [dict(e=d["e"], y=d["y"]) for d in claims] for g, claims in G.items()}, open(TMP / "claims.pkl", "wb"))
for n in ("now", "was", "main"):  # one tree at a time
    assert not subprocess.run([sys.executable, "-I", "-B", __file__, "worker", f"/w/{n}-tree", CORE, n]).returncode, "a worker failed"
now, was_, main = (json.load(open(TMP / f"{n}.json")) for n in ("now", "was", "main"))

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


total, total_was, shown = [], [], 0
for g, claims in G.items():
    parts, before, wrong, losers = collections.defaultdict(list), [], collections.Counter(), []
    for d, new, was, old in zip(claims, now[g], was_[g], main[g]):
        y, e, law = d["y"], d["e"], float(d["law"])
        asked = newrule.look(rules, e, y)
        wrong["now, model and hand rule"] += not near(new, asked[1] if asked else hand(e, y))
        wrong["main, model and hand rule"] += not near(old, float(rules.model(e, y, "main")))
        wrong["moved in this round"] += not near(new, was)
        wrong["right then, not now"] += near(was, law) and not near(new, law)
        wrong["right now, not then"] += near(new, law) and not near(was, law)
        wrong["entered amount had partial weeks"] += d["paid"] % rules.terms(d["c"], d["c"]["start"])["w"] != 0
        parts["the rule doesn't ask" if asked is None else "main's result, held: last year's weeks would give the amount" if asked[0] else "main's result, held: they wouldn't"].append((law, new, old))
        before.append((law, was, old))
        far = abs(new - law) - abs(old - law)
        if far > 0.005 or (near(old, law) and not near(new, law)):
            losers.append((round(far, 2), "law", law, "now", new, "before", was, "main", old, str(d["c"]["start"]), {k: v for k, v in e[y - 1].items() if k in ("h", "t", "weeks", "earned")}, e[y]["weeks"], e[y]["earned"], e[y]["paid_entered"]))
    rows = [r for part in parts.values() for r in part]
    print(f"## {g}\n   now    {tally(rows)}\n   before {tally(before)}\n   differ {dict(wrong)}")
    for k in sorted(parts):
        print(f"   {k}: {tally(parts[k])} | too high by {max(q[1] - q[0] for q in parts[k]):.2f}, too low by {max(q[0] - q[1] for q in parts[k]):.2f}")
    if len(total) < 2000:
        total += rows
        total_was += before
        print("   the groups so far:", tally(total), "| before", tally(total_was))
    for row in sorted(losers, key=lambda r: -r[0])[:max(0, min(25, 200 - shown))]:
        shown += 1
        print("   loser:", row)
at = now["25 of every group, one by one"]
print("reported amounts, 25 of every group: amounts that differ alone and in the group", sum(not near(at[n], now[g][i]) for n, (g, i) in enumerate(SAMPLE)), "of", len(SAMPLE))
# The hand rule on larger draws: how often last year's entries explain the amount although they are another claim's.
for title, claims in (("this claim, partial weeks only", this_claims(10000, 20263001, False)), ("this claim, full and partial weeks", this_claims(10000, 20263101, True)), ("an earlier claim, the same wages", earlier_claims(10000, 20263201, True)), ("an earlier claim, other wages", earlier_claims(10000, 20263301, False))):
    parts = collections.defaultdict(list)
    for d in claims:
        explained, amount = newrule.look(rules, d["e"], d["y"])
        parts["last year's weeks would give the amount" if explained else "they wouldn't"].append((float(d["law"]), amount, float(rules.model(d["e"], d["y"], "main"))))
    for k in sorted(parts):
        print(f"by hand, {title}, {k}: {tally(parts[k])}")
print("REPORTED DONE")
