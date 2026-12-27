"""Homes of this round. 1: a couple on one return, with support received in one month, in some months or all year, entered for a child or for an adult; every home with no id, with one id
and with every id. 2: a stepfamily in which both earn and pay for child care, with the payer entered. 3: a parent without wages who pays support and gets some, in steps of a dollar."""
import copy, law_nd
from sweep_homes import Draw
from year_homes import Y, at, build, people, rows_of, spell
MONTHS = [f"{Y}-{m:02d}" for m in range(1, 13)]


def couple(d, sort):
    a = dict(id="a", age=d.age(23, 45), spouse="b"); b = dict(id="b", age=d.age(23, 50), spouse="a"); top = min(17, a["age"] - 18, b["age"] - 18)
    if d.yes(.5): a["wages"] = d.dollars(900, .8, 50, 4000)
    if d.yes(.6): b["wages"] = d.dollars(1100, .7, 100, 5000)
    if d.yes(.08): (a if d.yes(.5) else b)["other"] = d.dollars(350, .6, 30, 1500)
    if d.yes(.08): (a if d.yes(.5) else b)["pays"] = [dict(amount=d.dollars(250, .5, 40, 900), ordered=True, alimony=False)]
    who = {"a child each": [["a"], ["b"]], "her child": [["a"]], "his child": [["b"]], "both are the parents": [["a", "b"]]}[sort]
    for _ in range(d.of([(0, .55), (1, .3), (2, .15)])): who.append(who[0] if sort != "a child each" else ["a", "b"])
    kids = [dict(id=f"c{i}", age=d.age(0, top), parents=list(w)) for i, w in enumerate(who)]
    return [a, b, *kids], [[["a", "b"], [k["id"] for k in kids]]]


def month_homes(size, seed=2712):
    d, out = Draw(seed), []
    for i in range(size):
        sort = d.of([("a child each", .35), ("her child", .3), ("his child", .1), ("both are the parents", .25)]); ps, ret = couple(d, sort)
        when = d.of([("one month", .4), ("some months", .35), ("all year", .25)]); months = {d.age(1, 12)} if when == "one month" else spell(d) if when == "some months" else set(range(1, 13))
        amount = d.dollars(260, .6, 30, 900); parent = d.yes(.4); getter = d.of([("a", .6), ("b", .4)]); pays = any(q.get("pays") for q in ps)
        for ids in ("none", "one", "all"):
            def change(h, m, truth):
                h["entered"] = {**h["entered"], "for_parent": parent}
                if m in months:
                    if sort == "both are the parents": at(h, getter)["gets"] = [{"amount": amount, "for": "away", "state": truth == "agency"}]
                    else: at(h, "c0")["gets"] = [{"amount": amount, "for": "c0", "state": truth == "agency"}]
            h = build(f"month-{ids}-{i}", f"couple, {dict(none='no id', one='one id', all='every id')[ids]}, support in {when}, {sort}", ps, ret, ids=ids, changes=change, alt=["direct", "agency"])
            out.append({**h, "monthly": when != "all year", "fits": sort if ids == "none" else None})
    return out


class Left(law_nd.Home):
    """Keeps what is left of the stepparent's income."""
    def deemed(self, adults, others, step=False):
        v = super().deemed(adults, others, step)
        if step: self.left = float(v)
        return v


def payer_entered(size, seed=2713):
    d, out = Draw(seed), {"a": [], "b": []}
    for i in range(size):
        ps, ret = people(d, "stepfather", hers=1, his=1, plain=d.yes(.5)); amount = d.dollars(330, .7, 30, 900)
        for payer in "ab":
            def change(h, m, truth): h["care"] = dict(amount=amount, by=payer)
            h = build(f"payer-{payer}-{i}", f"both earn, care all year, entered that {'she' if payer == 'a' else 'he'} pays", ps, ret, changes=change); e = rows_of(h, 1)
            if payer == "a":
                for q, r in zip(ps, e["people"]):
                    r["nd_tanf_is_stepparent"] = {m: q["id"] == "b" for m in MONTHS}; r["nd_tanf_is_left_out_child"] = {m: q.get("parents") == ["a", "b"] for m in MONTHS}
            else:
                left = []
                for m, x in enumerate(h["truths"]["one"], 1): w = Left(x, (int(Y), m)); w.left = 0.0; w.total(); left.append(w.left)
                for q, r in zip(ps, e["people"]): r["nd_tanf_stepparent_income"] = {m: v if q["id"] == "b" else 0 for m, v in zip(MONTHS, left)}
                e["spm_unit"]["nd_tanf_work_child_care_expenses"] = {m: 0 for m in MONTHS}
            out[payer].append((h, e))
    return out


def pays_and_gets():
    out = []
    for kids, gets, pays in ((1, range(700, 739), range(150, 211)), (2, range(920, 962), range(200, 271))):
        for s in gets:
            for p in pays:
                a = dict(id="a", age=30, pays=[dict(amount=p, ordered=True, alimony=False)]); ks = [dict(id=f"c{j}", age=8 - j, parents=["a"]) for j in range(kids)]
                def change(h, m, truth): at(h, "c0")["gets"] = [{"amount": s, "for": "c0", "state": False}]
                out.append({**build(f"pays {p}, gets {s}", f"a parent without wages, {kids} child{'ren' if kids > 1 else ''}, pays and gets support, steps of $1", [a, *ks], [[["a"], [k["id"] for k in ks]]], changes=change), "monthly": False})
    return out
