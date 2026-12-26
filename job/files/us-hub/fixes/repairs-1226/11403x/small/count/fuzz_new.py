"""Random homes of two or three adults with every id and fact entered. Which end further from the law than on main? fuzz_new.py N SEED MONTH..."""
import collections, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); os.environ.setdefault("COUNT_STATE", "nd")
import law_nd, twin_before as OLD, twin_nd as NEW
from kinds_new import home, pay
from law_nd import Home
from sweep_homes import Draw


def one(d, ids="all"):
    wed = d.yes(.6); a = dict(id="a", age=d.age(28, 45)); b = dict(id="b", age=d.age(28, 50)); people = [a, b]
    if wed: a["spouse"], b["spouse"] = "b", "a"
    g = None
    if d.yes(.25):
        g = dict(id="g", age=d.age(18, 24), parents=d.of([(["a"], .5), (["b"], .2), (["a", "b"], .3)])); a["age"], b["age"] = max(a["age"], g["age"] + 17), max(b["age"], g["age"] + 17)
        if g["age"] == 18 and d.yes(.5): g["student"] = True
        people.append(g)
    for q in people:
        if d.yes(.65 if q is not g else .5): q["wages"] = d.dollars(1400, .7, 100, 6000)
        if d.yes(.08): q["ssi"] = True; q.pop("wages", None)
        elif q is not g and d.yes(.08): q["incapacitated"] = True
        if d.yes(.12): q["pays"] = [dict(amount=d.dollars(300, .5, 40, 900), ordered=True, alimony=False)]
        if q is not a and d.yes(.1): q["premiums"] = d.dollars(150, .5, 20, 600)
    kids = []
    for i in range(1 + int(d.r() * 3)):
        k = dict(id=f"c{i}", age=d.age(0, 12), parents=d.of([(["a"], .35), (["b"], .2), (["a", "b"], .45)]))
        if d.yes(.1): k["ssi"] = True
        kids.append(k)
    y = None
    if g and not g.get("student") and not g.get("ssi") and d.yes(.12): g["pregnant"] = True
    if g and not g.get("student") and d.yes(.5): y = dict(id="y", age=d.age(0, 2), parents=["g"])
    r = None
    if d.yes(.05): r = dict(id="r", age=d.age(0, 10), parents=[], caretaker="a")
    extra = {"r": {"parent_1_id": 77, "parent_2_id": 78}} if r else {}
    first, second = ["a"], ["b"]; dep = lambda q: q["id"]
    own = g and not g.get("student") and d.yes(.5)
    mine = [k["id"] for k in kids if wed or "a" in k["parents"]] + (["r"] if r else []); his = [k["id"] for k in kids if not wed and "a" not in k["parents"]]
    if g and not own:
        if wed or "a" in g["parents"]: mine += ["g"] + (["y"] if y else [])
        else: his += ["g"] + (["y"] if y else [])
    ret = [[["a", "b"], mine]] if wed else [[["a"], mine], [["b"], his]]
    if own: ret.append([["g"], ["y"] if y else []])
    h = home([*people, *kids, *([y] if y else []), *([r] if r else [])], ret, ids, extra=extra)
    if d.yes(.15): h["care"] = dict(amount=d.dollars(200, .5, 40, 380), by="a") if a.get("wages") and any(k["parents"] == ["a"] and not k.get("ssi") for k in kids) else {}
    return h


def kind(h):
    p = {q["id"]: q for q in h["people"]}; kids = [q for q in h["people"] if q["id"][0] == "c"]; has = lambda s: any(sorted(k["parents"]) == s for k in kids)
    ad = lambda f: "+".join(i for i in "abg" if i in p and p[i].get(f))
    return ("wed" if p["a"].get("spouse") else "not wed", "hers " * has(["a"]) + "his " * has(["b"]) + "common" * has(["a", "b"]), "g" + ("(own)" if any(f == ["g"] for f, _ in h["returns"]) else "(dep)") + ("+y" if "y" in p else "") + ("+preg" if p["g"].get("pregnant") else "") + (" earns" if p["g"].get("wages") else "") if "g" in p else "", "r" * ("r" in p), "ssi " + ad("ssi"), "sick " + ad("incapacitated"), "child ssi" * any(k.get("ssi") for k in kids), "care" * bool(h.get("care")))


if __name__ == "__main__":
    N, seed = int(sys.argv[1]), int(sys.argv[2]); d = Draw(seed); hs = [one(d) for _ in range(N)]
    for m in [tuple(map(int, x.split("-"))) for x in sys.argv[3:]]:
        for name, f in (("before", OLD.new), ("new", NEW.new)):
            c = collections.Counter(); far = collections.defaultdict(list)
            for h in hs:
                law = Home(h, m).total(); a = NEW.U(h, m).main(); b = f(NEW.U(h, m)); g = abs(b - law) - abs(a - law); c["further"] += g > .5; c["nearer"] += g < -.5; c["right only main"] += abs(a - law) < .5 <= abs(b - law)
                if g > .5: far[kind(h)].append((g, a, b, law, h))
            print(m, name, dict(c))
            if name == "new":
                for k, v in sorted(far.items(), key=lambda t: -len(t[1]))[:25]:
                    t = max(v, key=lambda e: e[0]); print("  ", len(v), k, "worst", round(t[0]), t[1:4], [{x: y for x, y in q.items() if x != "spouse"} for q in t[4]["people"]], t[4].get("care"))
