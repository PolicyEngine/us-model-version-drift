"""tally_sweep_ms.py FOLDER: compares the grant on main and with the repair to the grant by law, for Mississippi's made-up homes. Writes FOLDER/tally.json and prints tables."""
import collections, json, os, pathlib, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from law_ms import Home, by_law
from sweep_homes_ms import results, true_home

D = pathlib.Path(sys.argv[1]); homes, main, repair = (results(D, n) for n in ("homes", "main", "repair"))
WAYS = ["right, right", "right, wrong", "wrong, right", "wrong, nearer", "wrong, further", "wrong, as far"]
READINGS = dict(agency=dict(support="agency"), never=dict(up="never"), grown_child=dict(grown="child"), relative_in=dict(relative="in"))


def way(m, r, l):
    a, b = sum(abs(x - z) for x, z in zip(m, l)), sum(abs(y - z) for y, z in zip(r, l))
    if a < .5 and b < .5: return "right, right"
    if a < .5: return "right, wrong"
    if b < .5: return "wrong, right"
    return "wrong, nearer" if b < a - .5 else "wrong, further" if b > a + .5 else "wrong, as far"


def kinds(raw, h, month=1):
    """What stays open in the description, by what is true (h) and how it is entered (raw). A home can be of several kinds."""
    e, p, L = raw["entered"], {q["id"]: q for q in h["people"]}, Home(h, (2026, month)); got = set(); k = raw["kind"]
    minors = [i for i in p if L.minor(i)]; grown = [i for i in p if not L.minor(i)]; kids = [i for i in minors if L.child_age(i)]; ids = e["ids"] == "all"
    parents = {x for i in kids for x in L.parents(i)}; held = [(q["id"], g["for"], g["to"], g["amount"]) for q in p.values() for g in q.get("gets") or []]
    legal = [x for x in parents if not L.minor(x)]; out = lambda x: L.ssi(x) or L.alien(x); a, g = p.get("a"), p.get("g")
    step = [s for x in legal for s in [L.get(x, "spouse", None)] if s in p and any(s not in L.parents(i) for i in L.kids_of(x) if i in kids)]
    young = {x for i in kids for x in L.parents(i) if L.minor(x)}
    if step: got.add("stepparent, " + ("named by the ids" if ids and e["step"] and any(len(L.parents(i)) == 1 for i in kids) else "not named by the ids"))
    if k == "parent and partner": got.add("a partner who isn't the parent" + (", ids name the parent" if e["ids"] != "none" else ", no parent ids"))
    if legal and any(x in p and not L.minor(x) and x not in legal for y in legal for x in L.parents(y)): got.add("a grandparent next to a grown parent" + (", ids name the parent" if e["ids"] != "none" else ", no parent ids"))
    if any(i in grown and i not in legal and any(x in p for x in L.parents(i)) and not L.ssi(i) for i in p): got.add("a grown child of 18 or older" + (", ids name the parent" if e["ids"] != "none" else ", no parent ids"))
    if young and any(L.ssi(x) for x in young | set(kids)) and held and e["ids"] == "none" and not e["own"]: got.add("a parent under 18, SSI and support, nothing names the parent")
    if any(L.minor(f) and f in young and to in p for _, f, to, _ in held): got.add("support paid for a parent under 18")
    if len([x for x in young if out(x)]) > 1: got.add("two left-out parents of 17")
    old = [i for i in grown if L.ssi(i) and any(x in p for x in L.parents(i)) and i not in legal]
    onpar = [(f, to) for _, f, to, _ in held if f != to]
    if old and any(to in L.parents(o) for o in old for _, to in onpar) and any(f in kids for f, _ in onpar): got.add("a child of 18 or older on SSI, support entered on the parent" + (", ids" if ids else ", no parent ids"))
    if any(f in grown and not L.ssi(f) for f, _ in onpar): got.add("a child of 18 or older without SSI, support entered on the parent")
    if any(f in minors and to in grown and to not in L.parents(f) and L.parents(f) for f, to in onpar): got.add("support for a grandchild entered on the grandparent")
    if any(q.get("savings") and (L.ssi(q["id"]) or q["id"] in grown and q["id"] not in legal) for q in p.values()) and sum(q.get("savings") or 0 for q in p.values()) > 2000: got.add("savings of somebody who is left out")
    if any(L.ssi(i) for i in kids) and any(not L.ssi(i) for i in kids) and onpar: got.add("several children, one on SSI, support entered on the parent")
    if any(L.alien(i) for i in kids) and onpar: got.add("a child without an eligible status, support entered on the parent")
    if any(L.alien(i) for i in kids) and any(f == to and L.alien(f) for _, f, to, _ in held): got.add("a child without an eligible status, support entered on the child")
    sets = []
    for i in kids:
        r = L.roots(i)
        if i in {x for j in kids for x in L.roots(j)} or not L.deprived(i): continue
        sets = [s for s in sets if not s & r] + [set().union(r, *[s for s in sets if s & r])]
    if len(sets) > 1: got.add("two sets of children, two cases by law")
    if any(q.get("pregnant") and not L.minor(q["id"]) for q in p.values()): got.add("pregnancy")
    two = [i for i in kids if len(L.parents(i)) == 2]
    if two and not any(L.deprived(i) for i in two): got.add("two able parents, the main earner at work or without a work history")
    if k.startswith("relative"):
        r = p["a"]
        if not raw["returns"][0][0]: got.add("a sister who raises a child, claimed elsewhere")
        if r.get("spouse") in p: got.add("two grandparents raise a child")
        if not L.kids_of("a"):
            stay, go = by_law(dict(h, people=[dict(q, savings=1e9) if q["id"] in ("a", r.get("spouse")) else q for q in h["people"]]), (2026, month))[0], by_law(h, (2026, month), dict(relative="in"))[0]
            if stay >= go and not out("a") and any(not L.ssi(i) for i in kids): got.add("a relative with income, who may stay out of the case")
            if L.alien("a") and (r.get("wages") or r.get("other")): got.add("a relative without an eligible status, with income")
    if k == "minor parent, with a relative": got.add("a relative of a parent under 18, who may stay out") if (p["a"].get("wages") or p["a"].get("other")) and not out("a") else None
    if k.startswith("minor parent, in") and p["a"].get("spouse"): got.add("a parent under 18 in the home of both parents")
    if not h["good_cause"]: got.add("a parent under 18 alone without good cause")
    if any(L.minor(i) and q.get("wages") and not q.get("pupil", True) for i, q in p.items()): got.add("wages of a child out of school")
    if any(e["related"].get(i) is False for i in e["related"]) and k == "two parents" and e["ids"] == "none": got.add("an unmarried parent marked as not related, no parent ids")
    if e["ids"] == "one" and two: got.add("only one of two parents named")
    if h.get("care"): got.add("care costs")
    if any(q.get("turns18") for q in p.values()): got.add("a birthday at 18 during the year")
    if any(L.minor(i) and q["age"] == 18 and q.get("wages") and q.get("student") for i, q in p.items()): got.add("wages of a pupil who turns 18 later in the year")
    if e["own"] and e["ids"] != "none" and any(i in grown and i not in legal and L.kids_of(i) and not any(i in (L.parents(j)[:1] if e["ids"] == "one" else L.parents(j)) for j in p) for i in p): got.add("a grandparent with own_children_in_household whom no id names")
    return got


rows = []
for h, m, r in zip(homes, main, repair):
    if h["kind"] == "anchor" or h["kind"].startswith("focus"): continue
    assert m["ssi"] == r["ssi"], h["n"]
    t = true_home(h, m["ssi"]); law = [by_law(t, (2026, k))[0] for k in range(1, 13)]
    rows.append(dict(n=h["n"], kind=h["kind"], ids=h["entered"]["ids"], how=h["entered"]["ssi"], main=m["months"], repair=r["months"], law=law, true=t, home=h, m=m, r=r, open=kinds(h, t)))
if __name__ == "__main__":
    out = {"homes": len(rows)}; has = lambda x, f: any(f(q) for q in x["true"]["people"]); ssi = lambda q: q.get("ssi") and (q["ssi"] is True or q["ssi"][0])
    groups = {"somebody on SSI, entered": lambda x: x["how"] == "entered" and has(x, ssi), "somebody on SSI, worked out by the model": lambda x: x["how"] != "entered" and has(x, ssi), "a child under 18 on SSI": lambda x: has(x, lambda q: ssi(q) and q["age"] < 18),
              "a parent on SSI": lambda x: has(x, lambda q: ssi(q) and any(q["id"] in (k.get("parents") or []) for k in x["true"]["people"] if k["age"] < 18)), "somebody without an eligible status": lambda x: has(x, lambda q: q.get("alien")), "a child under 18 without one": lambda x: has(x, lambda q: q.get("alien") and q["age"] < 18),
              "a grown child of 18 to 24": lambda x: has(x, lambda q: q["id"] == "g"), "support, entered on a parent": lambda x: has(x, lambda q: any(z["to"] != z["for"] and z["to"] in [y for p in x["true"]["people"] if p["id"] == z["for"] for y in p.get("parents") or []] for z in q["gets"])),
              "support, entered on the child": lambda x: has(x, lambda q: any(z["to"] == z["for"] for z in q["gets"])), "support, entered on a relative": lambda x: has(x, lambda q: any(z["to"] != z["for"] and z["to"] not in [y for p in x["true"]["people"] if p["id"] == z["for"] for y in p.get("parents") or []] for z in q["gets"])),
              "parent ids complete": lambda x: x["ids"] == "all", "no parent ids": lambda x: x["ids"] == "none", "none of these": lambda x: not has(x, lambda q: ssi(q) or q.get("alien") or q["gets"] or q["id"] == "g")}
    for label, months in (("January", [0]), ("October", [9]), ("year", list(range(12)))):
        c, w, moved = collections.Counter(), collections.Counter(), []
        for x in rows:
            m, r, l = ([x[k][i] for i in months] for k in ("main", "repair", "law")); x["way"] = v = way(m, r, l); c[v] += 1
            change = sum(abs(a - b) for a, b in zip(m, r)); w[v] += change; x["change"] = change
            x["gain"] = sum(abs(a - z) - abs(b - z) for a, b, z in zip(m, r, l))
            if change > .5: moved.append(x)
        near = [x for x in moved if x["gain"] > .5]; far = [x for x in moved if x["gain"] < -.5]
        t = dict(all={k: c[k] for k in WAYS}, dollars_moved={k: round(w[k]) for k in WAYS}, moved=len(moved), nearer=len(near), further=len(far), as_far=len(moved) - len(near) - len(far), up=sum(sum(x["repair"][i] - x["main"][i] for i in months) > 0 for x in moved),
                 dollars_nearer=round(sum(x["gain"] for x in near)), dollars_further=round(-sum(x["gain"] for x in far)), error_main=round(sum(abs(x["main"][i] - x["law"][i]) for x in rows for i in months)), error_repair=round(sum(abs(x["repair"][i] - x["law"][i]) for x in rows for i in months)))
        t["open"] = {}
        for k in sorted({k for x in rows for k in x["open"]}):
            f = [x for x in far if k in x["open"]]
            t["open"][k] = dict(homes=sum(k in x["open"] for x in rows), moved=sum(k in x["open"] for x in moved), nearer=sum(k in x["open"] for x in near), further=len(f), further_only=sum(x["open"] == {k} for x in f), right_to_wrong=sum(x["way"] == "right, wrong" for x in f),
                                right_to_wrong_over_1000=sum(x["way"] == "right, wrong" and x["change"] * 12 / len(months) > 1000 for x in f))
        t["over_1000"] = sum(x["way"] == "right, wrong" and x["change"] * 12 / len(months) > 1000 for x in far)
        t["further_no_open_kind"] = [x["n"] for x in far if not x["open"]]
        size = lambda f: [sum(map(f, s)) for s in (rows, moved, near, far)]
        t["by_kind"] = {k: size(lambda x: x["kind"] == k) for k in sorted({x["kind"] for x in rows})}; t["by_group"] = {k: size(f) for k, f in groups.items()}
        out[label] = t
        print("=====", label); print(json.dumps({k: v for k, v in t.items() if k not in ("open", "by_kind", "by_group")}))
        for k in ("open", "by_kind", "by_group"):
            print("--", k, "" if k == "open" else "[homes, move, nearer, further]"); [print("  ", a, "|", list(b.values()) if k == "open" else b) for a, b in t[k].items()]
    print("===== the same homes under other readings of the law: move in January, nearer, further, right on main and wrong now")
    for name, how in READINGS.items():
        c = collections.Counter()
        for x in rows:
            if abs(x["main"][0] - x["repair"][0]) <= .5: continue
            l = by_law(x["true"], (2026, 1), how)[0]; a, b = abs(x["main"][0] - l), abs(x["repair"][0] - l); c["moved"] += 1; c["nearer" if b < a else "further" if b > a else "as far"] += 1; c["right, wrong"] += a == 0 and b > 0; c["now right"] += b == 0
        out[f"January, {name}"] = dict(c); print("  ", name, dict(c))
    json.dump(out, open(D / "tally.json", "w"), indent=1)
