"""Kinds that the 12,000 don't hold (the check's draws, seed 777, and more). Plain copies: main, the commit before, the new formulas. Law worked out apart."""
import collections, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); os.environ.setdefault("COUNT_STATE", "nd")
import law_nd, twin_before as OLD, twin_nd as NEW
from law_nd import Home
from sweep_homes import Draw


def home(people, returns, ids="all", away=True, **k):
    return dict(n=0, kind="x", people=people, returns=returns, good_cause=True, entered=dict(ids=ids, away=away, for_parent=False, exclusion=True, parent_flag=True, student=True), extra=k.pop("extra", {}), **k)


def adult(d, i, works, mid=1700, **k):
    q = dict(id=i, **k)
    if d.yes(works): q["wages"] = d.dollars(mid, .7, 100, 9000)
    return q


def pay(d, share, alimony=False): return [dict(amount=d.dollars(300, .5, 40, 900), ordered=True, alimony=alimony)] if d.yes(share) else []


def partner(d, common=True, away=True, ids="all", support=0, pays=0):
    a = adult(d, "a", .65, age=d.age(22, 45)); b = adult(d, "b", .80, age=d.age(22, 50)); n = 1 + d.yes(.35)
    kids = [dict(id=f"c{i}", age=d.age(3, min(17, a["age"] - 17)) if a["age"] > 22 else 4, parents=["a"]) for i in range(n)]
    if pays: a["pays"], b["pays"] = pay(d, .1), pay(d, pays)
    if support: d.support(kids, support)
    more = [dict(id="d", age=d.age(0, 3), parents=["a", "b"])] if common else []
    return home([a, b, *kids, *more], [[["a"], [k["id"] for k in kids + more]], [["b"], []]], ids, away)


def grown(d, own=False, ids="all"):
    a = adult(d, "a", .6, age=d.age(40, 55), spouse="b"); b = adult(d, "b", .82, age=d.age(41, 58), spouse="a")
    people = [a, b, dict(id="c", age=d.age(6, 16), parents=["a", "b"]), dict(id="g", age=d.age(19, 22), parents=["a", "b"]), dict(id="y", age=d.age(0, 2), parents=["g"])]
    if own and d.yes(.4): people[3]["wages"] = d.dollars(900, .6, 100, 4000)
    return home(people, [[["a", "b"], ["c"]], [["g"], ["y"]]] if own else [[["a", "b"], ["c", "g", "y"]]], ids)


def grandparents(d, child=True, away=True, ids="all"):
    a = adult(d, "a", .6, age=d.age(42, 60), spouse="b"); b = adult(d, "b", .75, age=d.age(42, 62), spouse="a")
    kids = [dict(id="c", age=d.age(6, 16), parents=["a", "b"])] if child else []
    extra = {f"y": {"parent_1_id": 600_000_077, "parent_2_id": 600_000_078 if away else 0}} if ids == "all" else {}
    return home([a, b, *kids, dict(id="y", age=d.age(0, 8), parents=[], caretaker="a")], [[["a", "b"], [k["id"] for k in kids] + ["y"]]], ids, extra=extra)


def step(d, hers=True, ssi_child=False, wife=False, premiums=False, six=False, common=0, pays=0, away=True, support=0, **k):
    a = adult(d, "a", .6, age=d.age(25, 45), spouse="b"); b = adult(d, "b", .82, age=d.age(25, 50), spouse="a")
    if wife: a = dict(id="a", age=a["age"], spouse="b", ssi=True)
    kids = [dict(id="c", age=d.age(2, 12), parents=["a"])] if hers else []
    if ssi_child: kids.append(dict(id="s", age=d.age(2, 12), parents=["a"], ssi=True))
    if d.yes(common): kids.append(dict(id="d", age=d.age(0, 3), parents=["a", "b"]))
    if premiums: b["premiums"] = d.dollars(180, .5, 20, 700)
    if pays: b["pays"] = pay(d, pays)
    if support: d.support(kids, support)
    return home([a, b, *kids], [[["a", "b"], [q["id"] for q in kids]]], "all", away, **({"six_months": True, "enrolled": True} if six else {}), **k)


def one_unknown(d):
    """Married, her child with an id, the other child without one: theirs, hers or his."""
    a = adult(d, "a", .6, age=d.age(25, 45), spouse="b"); b = adult(d, "b", .82, age=d.age(25, 50), spouse="a")
    who = d.of([(["a", "b"], .75), (["a"], .125), (["b"], .125)])
    return home([a, b, dict(id="c", age=d.age(4, 9), parents=["a"]), dict(id="d", age=d.age(0, 3), parents=who)], [[["a", "b"], ["c", "d"]]], extra={"d": {"parent_1_id": 0, "parent_2_id": 0}})


def pregnant_girl(d, ids="all"):
    a = adult(d, "a", .6, age=d.age(36, 50), spouse="b"); b = adult(d, "b", .82, age=d.age(36, 52), spouse="a")
    return home([a, b, dict(id="m", age=d.age(15, 17), parents=["a", "b"], pregnant=True), dict(id="c", age=d.age(3, 13), parents=["a", "b"])], [[["a", "b"], ["m", "c"]]], ids)


def ssi_support(d):
    h = step(d, hers=False, ssi_child=True); s = h["people"][2]; s["gets"] = [{"amount": d.dollars(250, .6, 30, 800), "for": "s", "state": False}]; h["entered"]["for_parent"] = True
    if d.yes(.25): h["people"][0]["gets"] = [{"amount": s.pop("gets")[0]["amount"], "for": "away", "state": False}]
    return h


def step_support(d, own, away):
    """Support entered on a stepparent with dependents at home. own: a child of his own on SSI is there; away: it is for a child who lives elsewhere."""
    h = step(d, common=0 if own else 1); b = h["people"][1]; amount = d.dollars(300, .6, 30, 1500)
    if own: h["people"].append(dict(id="z", age=d.age(2, 12), parents=["b"], ssi=True)); h["returns"][0][1].append("z")
    if own and not away: h["people"][-1]["gets"] = [{"amount": amount, "for": "z", "state": False}]; h["entered"]["for_parent"] = True
    else: b["gets"] = [{"amount": amount, "for": "away", "state": False}]
    return h


def alimony(d, ids="none"):
    """A married couple of whom one gets alimony: a child each, only hers, or two common children."""
    a = adult(d, "a", .5, age=d.age(28, 45), spouse="b"); b = adult(d, "b", .82, age=d.age(28, 50), spouse="a"); a["alimony_in"] = d.dollars(350, .5, 50, 1200)
    who = d.of([((["a"], ["b"]), .34), ((["a"], ["a"]), .33), ((["a", "b"], ["a", "b"]), .33)])
    return home([a, b, dict(id="c", age=d.age(6, 11), parents=who[0]), dict(id="d", age=d.age(1, 5), parents=who[1])], [[["a", "b"], ["c", "d"]]], ids)


KINDS = dict(
    step_support_common=("stepfamily, common child, support for a child elsewhere entered on him", lambda d: step_support(d, False, True)),
    step_support_own_away=("stepfamily, his child on SSI, support for a child elsewhere entered on him", lambda d: step_support(d, True, True)),
    step_support_own_ssi=("stepfamily, his child on SSI, support for that child entered on him", lambda d: step_support(d, True, False)),
    alimony_noids=("married, alimony received, no ids", alimony),
    alimony_ids=("married, alimony received, ids", lambda d: alimony(d, "all")),
    P1_partner=("partner, common child, all ids", partner),
    P1_partner_noaway=("partner, common child, no id for the absent father", lambda d: partner(d, away=False)),
    P1_partner_noids=("partner, common child, no ids", lambda d: partner(d, ids="none")),
    partner_only=("partner, no common child, all ids", lambda d: partner(d, common=False)),
    partner_only_one=("partner, no common child, one id", lambda d: partner(d, common=False, away=False)),
    partner_support=("partner, common child, support received", lambda d: partner(d, support=1, pays=.2)),
    P1_grown=("two parents, younger child, grown dependent daughter with a baby", grown),
    grown_own=("the same, daughter has her own return", lambda d: grown(d, own=True)),
    grown_own_noids=("the same, own return, no ids", lambda d: grown(d, own=True, ids="none")),
    P1_grandparents=("grandparents, own child, grandchild, all ids", grandparents),
    grandparents_oneid=("the same, one id for the grandchild", lambda d: grandparents(d, away=False)),
    grandparents_only=("grandparents and a grandchild, two ids", lambda d: grandparents(d, child=False)),
    grandparents_only_one=("grandparents and a grandchild, one id", lambda d: grandparents(d, child=False, away=False)),
    step_ssi=("stepfamily, her child and her child on SSI", lambda d: step(d, ssi_child=True)),
    step_ssi_only=("stepfamily, only child on SSI", lambda d: step(d, hers=False, ssi_child=True)),
    step_ssi_common=("stepfamily, child on SSI, half with a common child", lambda d: step(d, ssi_child=True, common=.5)),
    step_wife=("stepfamily, parent on SSI", lambda d: step(d, wife=True)),
    step_wife_common=("stepfamily, parent on SSI, common child", lambda d: step(d, wife=True, common=1)),
    step_premiums=("stepfamily, premiums", lambda d: step(d, premiums=True, common=.35)),
    step_six=("stepfamily, first six months after a marriage on aid", lambda d: step(d, six=True, common=.35)),
    step_one_pays=("stepfamily, one id, he pays support", lambda d: step(d, away=False, pays=1)),
    step_one_premiums=("stepfamily, one id, he pays premiums", lambda d: step(d, away=False, premiums=True)),
    one_unknown=("married, one child without ids", one_unknown),
    pregnant_girl=("pregnant girl with both parents and a brother, ids", pregnant_girl),
    pregnant_girl_noids=("pregnant girl with both parents and a brother, no ids", lambda d: pregnant_girl(d, "none")),
    ssi_support=("stepfamily, only child on SSI, support entered for the mother", ssi_support),
)
SIZE = 2000
SENT = ("step_support_common", "step_support_own_away", "step_support_own_ssi", "alimony_noids", "alimony_ids", "P1_partner", "P1_partner_noids", "partner_only", "partner_support", "P1_grown", "grown_own", "P1_grandparents", "grandparents_only", "step_ssi", "step_ssi_only", "step_wife", "step_premiums", "step_six", "step_one_pays", "step_one_premiums", "one_unknown", "ssi_support", "pregnant_girl")


def count(f, N=2000, seed=777, months=((2026, 1), (2026, 4), (2026, 8)), **kw):
    d = Draw(seed); hs = [f(d) for _ in range(N)]; out = []
    for m in months:
        for name, now in (("before", lambda u: OLD.new(u)), ("new", lambda u: NEW.new(u, **kw))):
            c = collections.Counter(); worst = (0,)
            for h in hs:
                law = Home(h, m).total(); a = NEW.U(h, m).main(); b = now(NEW.U(h, m)); ra, rb = abs(a - law) < .5, abs(b - law) < .5
                c["both" if ra and rb else "now" if rb else "main" if ra else "neither"] += 1
                c["nearer"] += abs(b - law) < abs(a - law) - .5; far = abs(b - law) - abs(a - law); c["further"] += far > .5
                if far > worst[0]: worst = (round(far), a, b, law, [(q["id"], q.get("wages"), [x["amount"] for x in q.get("pays") or []]) for q in h["people"][:2]])
            out.append((m, name, c, worst))
    return out


if __name__ == "__main__":
    for key in sys.argv[1:] or KINDS:
        title, f = KINDS[key]; print("==", key, ":", title)
        for m, name, c, worst in count(f): print(f"  {m} {name:6} both {c['both']:4} now {c['now']:4} main {c['main']:4} neither {c['neither']:4}  nearer {c['nearer']:4} further {c['further']:4} ratio {c['nearer'] / max(c['further'], 1):.1f}  worst {worst}")
