"""On a GitHub runner, plain copies only: larger sets of made-up families by the kinds that their entries fit. Prints counts and at most 60 losers."""
import collections, copy, json, os, pathlib, sys
from multiprocessing import Pool
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); os.environ["COUNT_STATE"] = "nd"
import kinds_new
from kinds_nd import kinds
from law_nd import Home, by_law
from sweep_homes import draw, draw_stepfamilies, settled
from twin_nd import U, new

Y = int(os.environ.get("YEAR", "2026"))


def one(item):
    label, h, entered = item; g = entered or h; rows = []; allowed = bool(g["entered"].get("settle") and g["good_cause"]); u = lambda k: U(g, (Y, k))
    for k in range(1, 13):
        a, b = u(k).main(), new(u(k), allowed=allowed)
        if abs(a - b) <= .5: rows.append((k, a, b, None, [])); continue
        rows.append((k, a, b, by_law(h, (Y, k))[0], [x for x in kinds(g, k, Y) if x[0] != "-"]))
    return label, str(h["n"]), h["kind"], sum(q["age"] < 18 for q in h["people"]), any(not z.get("ordered", True) for q in h["people"] for z in q.get("pays") or []), rows


def items():
    for h in draw(60000, 4711): yield "60,000 families", h, None
    for h in draw_stepfamilies(20000, 4711): yield "20,000 stepfamilies", h, None
    for h in settled(draw(20000, 4712)): yield "20,000 every fact", h, None
    for h in draw(60000, 4711):
        if h["kind"] == "two parents":
            g = copy.deepcopy(h); [q.pop("incapacitated", None) for q in g["people"]]; yield "8 incapacity not entered", h, g
        if h["kind"] in ("two parents", "parent and stepparent"):
            g = copy.deepcopy(h); g["entered"]["ids"] = "all"
            for q in g["people"]:
                if h["kind"] != "two parents" and q["id"][0] == "c": q["parents"] = ["a", "b"]
            yield "7 ids name a stepparent as a parent", h, g
    d = kinds_new.Draw(777)
    for i in range(6000):
        h = kinds_new.partner(d, common=True, support=1); h["entered"]["exclusion"] = d.yes(.6); yield "4 partner, common child, support", {**h, "n": i}, None
    d = kinds_new.Draw(777)
    for i in range(2000): yield "6 pregnant girl, both parents, brother", {**kinds_new.pregnant_girl(d), "n": i}, None
    # Kind 2: married, one id, only wages. Both families for the same entries.
    for name, his in (("2 one id, only wages, his child", True), ("2 one id, only wages, another man's child", False)):
        for partial in (0, 1):
            d = kinds_new.Draw(31)
            for i in range(3000):
                a, b = kinds_new.adult(d, "a", .6, age=d.age(27, 45), spouse="b"), kinds_new.adult(d, "b", .8, age=d.age(27, 50), spouse="a")
                kids = [dict(id="c", age=d.age(4, 9), parents=["a", "b"] if his else ["a"])] + ([dict(id="d", age=d.age(0, 3), parents=["a", "b"])] if partial else [])
                yield name + (", beside a common child" if partial else ""), {**kinds_new.home([a, b, *kids], [[["a", "b"], [k["id"] for k in kids]]], extra={"c": {"parent_2_id": 0}}), "n": i}, None


if __name__ == "__main__":
    t = collections.defaultdict(collections.Counter); year = collections.defaultdict(collections.Counter); worst = collections.defaultdict(lambda: (0,)); whole = collections.defaultdict(collections.Counter); show = []; combos = collections.Counter()
    with Pool(4) as pool:
        for label, n, kind, kids, unordered, rows in pool.imap(one, items(), chunksize=200):
            harm = 0; names = set(); no = False
            for k, a, b, l, got in rows:
                if l is None: continue
                x, y = abs(a - l), abs(b - l); harm += y - x; names |= set() if unordered and any(g[0] == "3" for g in got) else {g for g in got if g[0] != "3"}
                c = whole[label, k]; c["nearer"] += y < x - .5; c["further"] += y > x + .5; c["right only on main"] += x < .5 <= y
                for g in got or ["NO KIND"]:
                    c = t[label, g, k]; c["nearer"] += y < x - .5; c["further"] += y > x + .5; c["right only on main"] += x < .5 <= y
                if y > x + .5 or x < .5 <= y:
                    combos[label, k, "; ".join(got) or "NO KIND"] += 1
                    if not got and len(show) < 60 and label[0] not in "78": show.append((label, n, kind, k, a, b, l))
            for g in names | {"any"}:
                c = year[label, g]; c["nearer"] += harm < -.5; c["further"] += harm > .5
                key = (label, g, "1 or 2 children" if kids <= 2 else "3 or more"); worst[key] = max(worst[key], (round(harm), n, kind, sum(r[1] for r in rows), sum(r[2] for r in rows)), key=lambda v: v[0])
    print("== by month"); [print("  ", k, dict(c), round(c["nearer"] / max(1, c["further"]), 1)) for k, c in sorted(t.items(), key=str) if k[2] in (1, 4, 8, 11)]
    print("== over the year"); [print("  ", k, dict(c), round(c["nearer"] / max(1, c["further"]), 1)) for k, c in sorted(year.items(), key=str)]
    print("== largest yearly harm"); [print("  ", k, v) for k, v in sorted(worst.items(), key=str)]
    print("== further or right only on main"); [print("  ", v, k) for k, v in sorted(combos.items(), key=str) if k[1] in (1, 4, 8, 11)]
    print("== all homes"); [print("  ", k, dict(c)) for k, c in sorted(whole.items(), key=str)]
    print("== without a kind"); [print("  ", x) for x in show]
