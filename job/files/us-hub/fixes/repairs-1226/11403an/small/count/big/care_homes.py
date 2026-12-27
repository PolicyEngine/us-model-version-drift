"""Stepfamilies with costs of child care, from April 2026. A home is drawn once and comes back once for each possible payer: only somebody with earnings
from the couple can pay (Manual 400-19-55-30-10: care "as a result of employment"). The entries are the same for both payers."""
import copy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); os.environ.setdefault("COUNT_STATE", "nd")
from sweep_homes import Draw
MONTHS = [(2026, m) for m in range(4, 13)] + [(2027, m) for m in range(1, 13)]


def stepfamily(d, n, who, plain):
    a = dict(id="a", age=d.age(23, 45), spouse="b"); b = dict(id="b", age=d.age(23, 50), spouse="a")
    if who in ("she", "both"): a["wages"] = d.dollars(900, .8, 50, 5000)
    if who in ("he", "both"): b["wages"] = d.dollars(1500, .6, 100, 6000)
    count = d.of([(1, .42), (2, .38), (3, .20)]); kids = [dict(id="c0", age=d.age(0, 12), parents=["a"])]
    for i in range(1, count):
        common = d.yes(.35); kids.append(dict(id=f"c{i}", age=d.age(0, 5) if common else d.age(0, 17), parents=["a", "b"] if common else ["a"]))
    care = d.dollars(330, .7, 30, 900 * min(count, 2))
    if not plain:  # other income, support in and out, premiums, a child of 16 with a job
        for q in (a, b):
            if d.yes(.10): q["other"] = d.dollars(350, .6, 30, 1500)
            if d.yes(.08): q["pays"] = [dict(amount=d.dollars(250, .5, 40, 900), ordered=True, alimony=d.yes(.2))]
        if d.yes(.12): b["premiums"] = d.dollars(160, .5, 20, 600)
        if d.yes(.20): kids[0]["gets"] = [{"amount": d.dollars(230, .6, 30, 800), "for": "c0", "state": False}]
        for k in kids:
            if k["age"] >= 16 and d.yes(.3): k["wages"] = d.dollars(400, .4, 100, 900)
            elif d.yes(.03) and k is not kids[0]: k["ssi"] = True  # the cost is for a child who gets aid, the first one
    return dict(n=n, kind=f"{who} earn{'s' if who != 'both' else ''}, {'nothing else' if plain else 'more facts'}", people=[a, b, *kids], returns=[[["a", "b"], [k["id"] for k in kids]]], good_cause=True,
                entered=dict(ids="all", away=True, for_parent=False, exclusion=True, parent_flag=True, student=True), extra={}, care=dict(amount=care, by=None))


def draws(size, seed=1226):
    d = Draw(seed); out = []
    for who, share in (("he", 1), ("she", .34), ("both", 1)):
        for plain in (True, False):
            for i in range(int(size * share)): out.append(stepfamily(d, f"{who[0]}{'p' if plain else 'm'}{i}", who, plain))
    return out


def readings(h):
    for x in ("a", "b"):
        if h["people"][0 if x == "a" else 1].get("wages"): yield x, {**h, "care": {"amount": h["care"]["amount"], "by": x}}


def grid():
    """The reading's grid and the largest yearly amounts: she earns nothing or $180, he $1 by $1."""
    for kids in (1, 2):
        for care in (380, 700):
            for hers in (0, 180):
                for w in range(200, 4001, 1 if kids == 1 else 2):
                    people = [dict(id="a", age=30, spouse="b"), dict(id="b", age=32, spouse="a", wages=w), *[dict(id=f"c{i}", age=8 - 3 * i, parents=["a"]) for i in range(kids)]]
                    if hers: people[0]["wages"] = hers
                    yield (kids, care, hers), dict(n=f"g{kids}-{care}-{hers}-{w}", kind="grid", people=people, returns=[[["a", "b"], [f"c{i}" for i in range(kids)]]], good_cause=True,
                                                   entered=dict(ids="all", away=True, for_parent=False, exclusion=True, parent_flag=True, student=True), extra={}, care=dict(amount=care, by=None))
