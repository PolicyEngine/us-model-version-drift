"""On a GitHub runner: draw the made-up Kansas claims that this round can move, and 2,000 of the earlier ones, run them through the model on main and on the new commit, and compare both with the law. Then montana.py does the same for Montana. Prints counts and a few losers."""
import collections, datetime as dt, json, math, os, pathlib, pickle, random, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent
ROUND = HERE.parents[2] / "12969u/small"
CLAIMS, CHECK = ROUND / "claims", ROUND / "check"
F = pathlib.Path(os.environ["PROBEDIR"])
TMP = pathlib.Path("/w/count-tmp")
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
            size = 1 if 'one by one' in group else 1000
            for start in range(0, len(at), size):
                part = at[start:start + size]
                people = {}
                for i in part:
                    e, person = claims[i]["e"], {}
                    for k, variable in NAMES.items():
                        given = {}
                        for year in e:
                            v = e[year][k]
                            if v is None or (k == "day" and v == 0) or (e[year].get("typed") is not None and k != "day"):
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

CORE = next(p for p in sys.path if "/runtime/core-" in p)
TMP.mkdir(exist_ok=True)
for name, sha in (("now", word("base")), ("was", word("wasbase")), ("main", word("main"))):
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
    print(name, "is", word({"now": "head", "was": "was", "main": "main"}[name]), "| core", CORE.rsplit("/", 1)[1])

sys.dont_write_bytecode = True
sys.path[:0] = [str(CLAIMS), str(CHECK), str(HERE)]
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
    """The amount that the rule gives now. Last year describes no claim if its start day is blank, or if it has no weeks and no benefit entered, or a benefit beside weekly earnings."""
    asked = newrule.look(rules, e, y)
    if asked:
        return asked[1]
    last, this = e.get(y - 1), e[y]
    if last and (not last["day"] or not last["weeks"] and (not last.get("typed") or last["earned"] > 0)):
        return float(rules.model({y: this}, y, "final"))
    if last and this["day"] < 0 and this["insured"] > 0 >= last["insured"] and last.get("typed") is None:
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
def sample(claims, n, seed):
    return random.Random(seed).sample(claims, n)


G = {"3,587 claims": OLD, "3,400 with a blank day": blank_day.blank_draws(9000, 20261227)[:3400],
     "500 older claims, same wages": [d for d in blank_day.blank_draws(9000, 20261228, True) if d["older"]][:500]}
for what, n in (("history", 600), ("history+wages left", 1200), ("weeks", 1200), ("wages left", 300), ("all but the amount", 600), ("all but the amount and the day", 600)):
    drawn = omit.omit_draws(4 * n + 200, 20261229 + n + len(what), what)[:n]
    if what == "history+wages left":  # those without an earlier benefit year leave nothing out
        drawn = [d for d in drawn if d["c"]["prior"]]
    G["left out: " + what] = drawn
for paid_before in (True, False):  # the earlier benefit year is entered for both years, the insured wages since only for the new one
    drawn = [d for d in omit.omit_draws(12000, 20261301, "none") if d["c"]["prior"] and d["c"]["received"] == paid_before and d["c"]["insured"]][:1000]
    for d in drawn:
        d["e"][d["y"] - 1].update(insured=0)
    G["left out: insured wages since an earlier year that " + ("paid" if paid_before else "paid nothing")] = drawn
drawn = []
for seed in range(20261302, 20261312):  # last year's day blank, the same wages, and pay since the earlier year above zero in both years, but not the same
    drawn += [d for d in blank_day.blank_draws(20000, seed, True) if d["e"][d["y"]]["insured"] > 0 < d["e"][d["y"] - 1]["insured"] != d["e"][d["y"]]["insured"]]
    if len(drawn) >= 2000:
        break
G["2,000 with other pay since the earlier year"] = drawn[:2000]
G["large draw, same wages"] = blank_day.blank_draws(60000, 131, True)
older, same = [], []
for seed in range(20261401, 20261440):  # F1: last year's day blank, the same wages and history, and an older claim that was paid before last January 1
    for d in blank_day.blank_draws(30000, seed, True):
        y, last, this = d["y"], d["e"][d["y"] - 1], d["e"][d["y"]]
        if not d["older"] and len(same) < 500:
            last["paid_entered"] = R0.choice([0, None])
            same.append(d)
        if not d["older"] or len(older) >= 1000 or not this["received"] or any(last[k] != this[k] for k in ("h", "t", "q", "prior", "received", "insured")):
            continue
        old_start = rules.first_day({y - 1: d["settled"][y - 1]}, y - 1)
        if (last["weeks"] or 0) > math.ceil(-this["day"] / 7) or (dt.date(y - 1, 1, 1) - old_start).days < 14:
            continue
        room = (dt.date(y - 1, 1, 1) - old_start).days // 7 - 1
        last["paid_entered"] = min(R0.choice([1, 2, 4, 8]), room) * rules.weekly(last["h"], old_start) * 100
        older.append(d)
    if len(older) >= 1000:
        break
G["older claims with a payment before last year"] = older
G["the same claim, zero or nothing entered as paid before last year"] = same
weeks = omit.omit_draws(12000, 20261501, "weeks")
had = [d for d in weeks if d["settled"][d["y"] - 1]["weeks"]][:1000]
none = [d for d in weeks if d["settled"][d["y"] - 1]["weeks"] == 0][:1000]
zero = [{**d, "e": {**d["e"], d["y"] - 1: {**d["e"][d["y"] - 1], "weeks": 0}}} for d in none]
G["weeks left out, next to somebody else's"] = had
G["weeks left out by everyone"] = had
G["weeks left out, one by one"] = had[:40]
G["truly no week, zero entered"] = zero
G["truly no week, blank next to somebody else's"] = none
G["truly no week, zero entered, one by one"] = zero[:40]
SAMPLE = [(g, i) for g in G if "one by one" not in g for i in random.Random(77).sample(range(len(G[g])), min(20, len(G[g])))]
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
        return "all"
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
    before = []
    SOMEBODY[0] = "somebody else" in g
    for d, new, was, old in zip(claims, now[g], was_[g], main[g]):
        y, e, law = d["y"], d["e"], float(d["law"])
        wrong["law, two calculations"] += not near(law, float(other.law(d["c"])[y]))
        wrong["now, model and hand rule"] += not near(new, hand(e, y))
        wrong["main, model and hand rule"] += not near(old, float(rules.model(e, y, "main")))
        before.append((law, was, old))
        wrong["moved in this round"] += not near(new, was)
        wrong["right then, not now"] += near(was, law) and not near(new, law)
        wrong["right then, not now, and not main's amount now"] += near(was, law) and not near(new, law) and not near(new, old)
        wrong["right now, not then"] += near(new, law) and not near(was, law)
        kinds[kind(d)].append((law, new, old))
        far = abs(new - law) - abs(old - law)
        if far > 0.005:
            losers.append((far, law, new, old, kind(d), str(d["c"]["start"]), {k: v for k, v in e[y - 1].items() if k in ("h", "t", "weeks", "insured", "paid_entered")}, e[y]["weeks"], e[y]["insured"]))
    if g == "3,587 claims":
        for name, amounts in (("before", was_[g]), ("now", now[g])):
            T = collections.defaultdict(list)
            for d, new, old in zip(claims, amounts, main[g]):
                y, e, law = d["y"], d["e"], float(d["law"])
                l = e.get(y - 1)
                x = {y: e[y]} if l and (not l["day"] or not l["weeks"]) else e
                shown = rules.state(x, y, "final")["shown"]
                blank = l and e[y]["day"] < 0 and not l["day"] and not shown
                T["day blank or this year" if e[y]["day"] >= 0 else "shown by the amount" if shown and (e[y].get("paid_entered") or 0) > 0 else "shown by last year" if shown else "not shown, last year entered with its day blank" if blank else "not shown, last year entered with zero weeks" if l and l["weeks"] == 0 else "not shown"].append((law, new, old))
            for k in sorted(T):
                print(f"   groups {name}: {k}: {tally(T[k])} | differ from main {sum(not near(q[1], q[2]) for q in T[k])} | too low by {max(q[0] - q[1] for q in T[k]):.2f}, too high by {max(q[1] - q[0] for q in T[k]):.2f}, main too low by {max(q[0] - q[2] for q in T[k]):.2f}, too high by {max(q[2] - q[0] for q in T[k]):.2f}")
    zeros = [(float(d["law"]), new, old) for d, new, old in zip(claims, now[g], main[g]) if d["e"].get(d["y"] - 1) and d["e"][d["y"] - 1]["weeks"] == 0]
    if zeros:
        print("   zero weeks entered for last year:", tally(zeros))
    print(f"## {g}\n   now    {tally([r for rows in kinds.values() for r in rows])}\n   before {tally(before)}\n   differ {dict(wrong)}")
    if len(kinds) > 1:
        for k in sorted(kinds):
            print(f"   {k}: {tally(kinds[k])}")
        one = [r for k, rows in kinds.items() if k in ("same claim, weeks fit", "older claim, same entries, weeks fit") for r in rows]
        print("   entries fit one claim:", tally(one))
        print("   the others:", tally([r for k, rows in kinds.items() if k not in ("same claim, weeks fit", "older claim, same entries, weeks fit") for r in rows]))
    for row in sorted(losers, key=lambda r: -r[0])[:3]:
        print("   further:", row)
for a, b in (("weeks left out, next to somebody else's", "weeks left out by everyone"), ("weeks left out, one by one", "weeks left out by everyone"), ("truly no week, zero entered", "truly no week, blank next to somebody else's"), ("truly no week, zero entered, one by one", "truly no week, zero entered")):
    print("Kansas amounts that differ now:", a, "|", b, "|", sum(not near(p, q) for p, q in zip(now[a], now[b])), "of", len(now[a]))
at = now["20 of every group, one by one"]
print("Kansas, 20 of every group: amounts that differ alone and in the group", sum(not near(at[n], now[g][i]) for n, (g, i) in enumerate(SAMPLE)), "of", len(SAMPLE), [(g, i) for n, (g, i) in enumerate(SAMPLE) if not near(at[n], now[g][i])][:10])
for title, drawn in [("large draw, other wages", blank_day.blank_draws(60000, 131))] + [("omit 40000 7: " + w, omit.omit_draws(40000, 7, w)) for w in ("history", "history+wages left", "weeks", "wages left")]:
    rows = [(float(d["law"]), hand(d["e"], d["y"]), float(rules.model(d["e"], d["y"], "main"))) for d in drawn]
    print(f"by hand, {title}: {tally(rows)}")
    if "older" in drawn[0] and "what" not in drawn[0]:
        for old in (True, False):
            print("     older" if old else "     same claim", tally([q for q, d in zip(rows, drawn) if bool(d["older"]) == old]))
sys.stdout.flush()
for script in ("reported.py", "older.py", "partial.py", "montana.py"):
    assert not subprocess.run([sys.executable, "-I", "-B", str(HERE / script), CORE]).returncode, script
print("COUNT DONE")
