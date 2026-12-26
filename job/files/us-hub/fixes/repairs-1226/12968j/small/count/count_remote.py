"""On a GitHub runner: draw the made-up Kansas claims that this round can move, and 2,000 of the earlier ones, run them through the model on main and on the new commit, and compare both with the law. Then montana.py does the same for Montana. Prints counts and a few losers."""
import collections, datetime as dt, json, math, os, pathlib, pickle, random, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent
ROUND = HERE.parents[2] / "12969u/small"
CLAIMS, CHECK = ROUND / "claims", ROUND / "check"
F = pathlib.Path(os.environ["PROBEDIR"])
TMP = pathlib.Path("/w/count-tmp")
MAIN = "4c05fcbd"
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
            for start in range(0, len(at), 1000):
                part = at[start:start + 1000]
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
for name, sha in (("now", word("base")), ("main", word("main"))):
    tree = f"/w/{name}-tree"
    git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if name == "now":
        git("apply", "--index", str(F / "change.patch"))
        assert git("write-tree") == word("tree.txt"), "another tree"
        print("now is", word("head"), "| core", CORE.rsplit("/", 1)[1])
    else:
        assert sha.startswith(MAIN)
        print("main is", sha)

sys.dont_write_bytecode = True
sys.path[:0] = [str(CLAIMS), str(CHECK)]
import rules, omit, blank_day  # the builder's hand rules and draws
import count as other  # the check's own calculation of the law and of main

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


def hand(e, y, new):
    """The amount that the rule gives, before this round or now."""
    NEW[0] = new
    last, this = e.get(y - 1), e[y]
    if last and new and this["day"] < 0 and last["day"] and this["insured"] > 0 >= last["insured"]:
        a, b = rules.first_day(e, y), rules.first_day(e, y - 1)
        if abs((a - b).days) < 364 and a >= dt.date(y - 1, 1, 1):  # one claim: last year takes this year's history
            e = {**e, y - 1: {**last, **{k: this[k] for k in ("prior", "received", "insured", "lh", "lt", "lq")}}}
    if last and last["weeks"] is None and SOMEBODY[0]:
        e = {**e, y - 1: {**e[y - 1], "weeks": 0}}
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


G = {"2,000 of the earlier claims": sample(OLD, 1000, 1) + sample(blank_day.blank_draws(9000, 20261227)[:3400], 1000, 2)}
for paid_before in (True, False):  # step 1: the earlier benefit year is entered for both years, the insured wages since only for the new one
    drawn = [d for d in omit.omit_draws(12000, 20261301, "none") if d["c"]["prior"] and d["c"]["received"] == paid_before and d["c"]["insured"]][:1000]
    for d in drawn:
        d["e"][d["y"] - 1].update(insured=0)
    G["insured wages since left out, an earlier year that " + ("paid" if paid_before else "paid nothing")] = drawn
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
G["not on the list: last year's weeks left out next to somebody else's"] = [d for d in weeks if d["settled"][d["y"] - 1]["weeks"]][:1000]
G["not on the list: last year's weeks truly zero, next to somebody else's"] = [d for d in weeks if d["settled"][d["y"] - 1]["weeks"] == 0][:1000]
pickle.dump({g: [dict(e=d["e"], y=d["y"]) for d in claims] for g, claims in G.items()}, open(TMP / "claims.pkl", "wb"))
running = [subprocess.Popen([sys.executable, "-I", "-B", __file__, "worker", f"/w/{n}-tree", CORE, n]) for n in ("now", "main")]
assert not [p for p in running if p.wait()], "a worker failed"
now, main = (json.load(open(TMP / f"{n}.json")) for n in ("now", "main"))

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
    for d, new, old in zip(claims, now[g], main[g]):
        y, e, law = d["y"], d["e"], float(d["law"])
        wrong["law, two calculations"] += not near(law, float(other.law(d["c"])[y]))
        wrong["now, model and hand rule"] += not near(new, hand(e, y, True))
        wrong["main, model and hand rule"] += not near(old, float(rules.model(e, y, "main")))
        was = hand(e, y, False)
        before.append((law, was, old))
        wrong["moved in this round"] += not near(new, was)
        wrong["right then, not now"] += near(was, law) and not near(new, law)
        wrong["right now, not then"] += near(new, law) and not near(was, law)
        kinds[kind(d)].append((law, new, old))
        far = abs(new - law) - abs(old - law)
        if far > 0.005:
            losers.append((far, law, new, old, kind(d), str(d["c"]["start"]), {k: v for k, v in e[y - 1].items() if k in ("h", "t", "weeks", "insured", "paid_entered")}, e[y]["weeks"], e[y]["insured"]))
    print(f"## {g}\n   now    {tally([r for rows in kinds.values() for r in rows])}\n   before {tally(before)}\n   differ {dict(wrong)}")
    if len(kinds) > 1:
        for k in sorted(kinds):
            print(f"   {k}: {tally(kinds[k])}")
        one = [r for k, rows in kinds.items() if k in ("same claim, weeks fit", "older claim, same entries, weeks fit") for r in rows]
        print("   entries fit one claim:", tally(one))
        print("   the others:", tally([r for k, rows in kinds.items() if k not in ("same claim, weeks fit", "older claim, same entries, weeks fit") for r in rows]))
    for row in sorted(losers, key=lambda r: -r[0])[:3]:
        print("   further:", row)
sys.stdout.flush()
subprocess.run([sys.executable, "-I", "-B", str(HERE / "montana.py"), CORE], check=True)
print("COUNT DONE")
