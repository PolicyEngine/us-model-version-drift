"""3,000 homes in which one child's second id is empty, 1,000 with support entered for a parent on SSI beside a partner, and 1,000 with a partner's savings."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); os.environ.setdefault("COUNT_STATE", "nd")
from kinds_new import Draw, adult, grandparents, grown, home, partner, pay


def person(d, i, works, **k):
    q = adult(d, i, works, **k)
    if d.yes(.12): q["other"] = d.dollars(600, .6, 50, 2500)
    if d.yes(.15): q["pays"] = pay(d, 1, alimony=d.yes(.2))
    return q


def couple(d, wed, his):
    """his: whether the older children are his too. Every child has two ids but one, whose second id is empty."""
    a, b = person(d, "a", .6, age=d.age(28, 45)), person(d, "b", .82, age=d.age(28, 50))
    if wed: a["spouse"], b["spouse"] = "b", "a"
    if d.yes(.1): b["premiums"] = d.dollars(180, .5, 20, 700)
    older = [dict(id=f"c{i}", age=d.age(4, 10), parents=["a", "b"] if his else ["a"]) for i in range(1 + d.yes(.35))]
    if d.yes(.3): d.support(older[:1], 1)
    kids = older + ([dict(id="d", age=d.age(0, 3), parents=["a", "b"])] if d.yes(.8) else [])
    extra = {older[0]["id"]: {"parent_2_id": 0}}
    if d.yes(.1): extra["b"] = {"own_children_in_household": sum("b" in k["parents"] for k in kids)}
    ids = [k["id"] for k in kids]
    return home([a, b, *kids], [[["a", "b"], ids]] if wed else [[["a"], ids], [["b"], []]], extra=extra)


def from_draw(d, n):
    while True:
        h = d.home(n); kids = [q for q in h["people"] if q["age"] < 18 and len(q.get("parents") or []) > 0 and q["id"] != "m"]
        if kids: break
    h["entered"].update(ids="all", away=True); q = kids[int(d.r() * len(kids))]; h["extra"] = {q["id"]: {"parent_2_id": 0}}
    return h


def one(d, n):
    kind = d.of([("draw", .4), ("partner, older child of another man", .14), ("unmarried parents", .14), ("stepfamily", .08), ("married parents", .12), ("grandparents", .06), ("grown daughter", .06)])
    if kind == "draw": h = from_draw(d, n)
    elif kind.startswith("partner"): h = couple(d, False, False)
    elif kind == "unmarried parents": h = couple(d, False, True)
    elif kind == "stepfamily": h = couple(d, True, False)
    elif kind == "married parents": h = couple(d, True, True)
    elif kind == "grandparents": h = grandparents(d, away=False)
    else:
        h = grown(d, own=True); h["extra"] = {"y": {"parent_2_id": 0}}
    return {**h, "n": f"o{n}", "kind": f"second id empty: {kind if kind != 'draw' else h['kind']}"}


def ssi_support(d, n):
    a = dict(id="a", age=d.age(22, 45), ssi=True); b = adult(d, "b", .9, age=d.age(22, 50)); amount = d.dollars(260, .5, 30, 800)
    kids = [dict(id="c", age=d.age(1, 12), parents=["a"], gets=[{"amount": amount, "for": "c", "state": False}])]
    if d.yes(.3): kids.append(dict(id="d", age=0, parents=["a", "b"]))
    h = home([a, b, *kids], [[["a"], [k["id"] for k in kids]], [["b"], []]]); h["entered"]["for_parent"] = True
    return {**h, "n": f"p{n}", "kind": "support entered for a parent on SSI, partner"}


def savings(d, n):
    h = partner(d, common=d.yes(.5)); a, b = h["people"][:2]; size = 1 + sum(k["parents"] == ["a"] for k in h["people"][2:]); limit = 15000 + 500 * (size - 2)
    total = 100 * limit + int(d.r() * 7) - 3; parts = [int(total * d.r() * .4), int(total * d.r() * .4)] if d.yes(.5) else [0, 0]; parts.append(total - sum(parts))
    his = [50000, 100000, 200000, 300000, 317250.37, 1250000][int(d.r() * 6)]; a["assets"] = f"{total / 100:.2f}"; b["assets"] = his
    h["extra"] = {**(h.get("extra") or {}), "a": dict(zip(("bank_account_assets", "stock_assets", "bond_assets"), [round(x / 100, 2) for x in parts])), "b": {"bank_account_assets": his}}
    for q in h["people"][2:]: h["extra"][q["id"]] = {**h["extra"].get(q["id"], {}), "bank_account_assets": 0, "stock_assets": 0, "bond_assets": 0}
    h["extra"]["b"].update(stock_assets=0, bond_assets=0)
    return {**h, "n": f"v{n}", "kind": "savings near the limit, partner with large savings"}


def homes():
    out = []
    for make, count, seed in ((one, 3000, 1311), (ssi_support, 1000, 1312), (savings, 1000, 1313)):
        d = Draw(seed); out += [make(d, n) for n in range(count)]
    return out
