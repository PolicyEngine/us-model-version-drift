"""Homes that no round before drew: a business loss together with a working student of 19 or 20, somebody on SSI (a child, a grown child, a spouse), somebody without a status, an unmarried partner, care costs and support.
mixed(): the homes. old_mix(): the rules until July 2024 for them, written apart from the model. kept(): by the entries alone, whether the family keeps main's grant because of the loss.
dependents(): a dependent of 21 or older on SSI with other income and a child 13 or 14 years younger, each worked out twice."""
import math
from sweep_homes_wa import DrawWa, holder
from n_new import PAY, GROSS

def mixed(count, seed=20261401):
    d = DrawWa(seed); out = []
    for n in range(count):
        kind = d.of([("one parent", .42), ("married parents", .20), ("spouse on SSI", .18), ("unmarried parents", .20)]); year = d.of([(2026, .5), (2024, .3), (2023, .2)]); new = year == 2026
        a = dict(id="a", age=d.age(40, 58)); people = [a]; b = None
        a["wages"] = d.dollars(1100, .45, 150, 2600); a["hours"] = round(a["wages"] / 17, 1)
        if d.yes(.93): a["business"] = -d.dollars(420, .7, 20, 2000)
        if d.yes(.10): a["other"] = d.dollars(200, .6, 30, 700)
        if kind != "one parent":
            b = dict(id="b", age=d.age(40, 58)); people.append(b)
            if kind != "unmarried parents": a["spouse"], b["spouse"] = "b", "a"
            if kind == "spouse on SSI": b["ssi"] = True; b["incapacitated"] = True; (b.update(other=d.dollars(200, .6, 30, 700)) if d.yes(.2) else None)
            elif d.yes(.3): b["wages"] = d.dollars(500, .5, 60, 1500); b["hours"] = 30
            if kind != "spouse on SSI" and b.get("wages") and d.yes(.15): b["business"] = -d.dollars(230, .6, 20, 900)
        if d.yes(.15): a["alien"] = True
        both = [q["id"] for q in people]; rest = []
        if d.yes(.72):
            g = dict(id="g", age=19 if d.yes(.55) else 20, parents=list(both), student="full" if d.yes(.9) else "part"); rest.append(g)
            if d.yes(.85): g["wages"] = d.dollars(650, .6, 60, 2400); g["hours"] = 20
            if g.get("wages") and d.yes(.05): g["business"] = -d.dollars(150, .6, 20, 600)
        if d.yes(.14):
            s = dict(id="s", age=d.age(21, 24), parents=list(both), ssi=True, incapacitated=True); rest.append(s)
            if d.yes(.7): s["other"] = d.dollars(300, .6, 40, 900)
        kids = [dict(id=f"c{i}", age=d.age(6, 16), parents=list(both)) for i in range(d.of([(1, .5), (2, .35), (3, .15)]))]
        if d.yes(.45): kids[0]["ssi"] = True; kids[0]["incapacitated"] = True; (kids[0].update(other=d.dollars(200, .6, 30, 600)) if d.yes(.2) else None)
        if new: d.support([k for k in kids if not k.get("ssi")], .12)
        people += [*rest, *kids]; more = {}
        if d.yes(.4):
            small = [k["id"] for k in kids if k["age"] < 13]
            if small: more["care"] = dict(amount=d.dollars(140, .5, 20, 380), by="a", **{"for": small})
        if d.yes(.25): a["paid"] = d.dollars(160, .6, 10, 700); a["paid_for"] = 1
        if new and d.yes(.05):
            for q in people:
                if q.get("ssi"): q["savings"] = 13000; break
        own = [["a", "b"]] if a.get("spouse") else [[x] for x in both]
        out.append(dict(n=f"m{n}", kind=f"loss, {kind}", part="mix", year=year, told=new and d.yes(.3), good_cause=True, people=people, returns=[[f, [q["id"] for q in [*rest, *kids]] if i == 0 else []] for i, f in enumerate(own)], **more,
                        entered=dict(ssi="entered", ids="all" if d.yes(.5) else "none", support=d.of([("parent", .5), ("child", .5)]), own=False, head=d.yes(.5), school="all", cash="person")))
    return out

def old_mix(h, off=True):
    """Half of the earnings count. For a spouse on SSI the standard for one person comes off, for a child on SSI and somebody without a status the difference between the standards. A grown child on SSI is no part of the family. A student's wages and a loss don't count. Support paid comes off, but not next to a spouse on SSI. off=False: a spouse on SSI by the difference."""
    y = h["year"]; ps = h["people"]; pay = PAY[y]; kid = lambda q: q["age"] < 18 or q["age"] in (19, 20) and (q.get("student") == "full")
    grown = [q for q in ps if q["id"] in ("a", "b")]; young = [q for q in ps if q["id"] not in ("a", "b") and kid(q)]; unit = [q for q in [*grown, *young] if not q.get("ssi") and not q.get("alien")]; n = len(unit)
    if not any(not q.get("ssi") for q in young) and not any(q.get("ssi") for q in young) or not n: return 0
    earned = sum(max(q.get("wages") or 0, 0) + max(q.get("business") or 0, 0) for q in grown); paid = sum(q.get("paid") or 0 for q in grown); gone = [q for q in [*grown, *young] if q not in unit]
    if earned - paid >= GROSS[y][min(len(grown) + len(young), 10)]: return 0
    mate = [q for q in gone if q.get("ssi") and q.get("spouse")] if off else []; others = len(gone) - len(mate); less = pay[min(n + others, 10)] - pay[min(n, 10)] + (pay[1] if mate else 0)
    ours = earned / 2 + sum(q.get("other") or 0 for q in grown) + sum(q.get("other") or 0 for q in young if q.get("ssi")); theirs = sum(q.get("other") or 0 for q in young if not q.get("ssi"))
    g = math.floor(pay[min(n, 10)] - max(ours - less - (0 if mate else paid), 0) - theirs + 1e-9); return g if g >= 10 else 0

def reasons_older(h):
    """By the entries alone: who makes the family keep main's grant next to a business loss. SSI counts only if it is entered. The head is the one entered, else the first of the oldest."""
    ps = h["people"]; e = h["entered"]; inside = {q["id"] for q in ps}
    if not any((q.get("wages") or 0) > 0 and (q.get("business") or 0) < 0 for q in ps): return []
    runs = next((q["id"] for q in ps if q["id"] == "a"), ps[0]["id"]); top = max(q["age"] for q in ps); head = runs if e["head"] else next(q["id"] for q in ps if q["age"] == top)
    pair = {head} | {q["id"] for q in ps if q.get("spouse") == head} | {q.get("spouse") for q in ps if q["id"] == head and q.get("spouse") in inside}
    held = lambda i: sum(g["amount"] for k in ps for g in k.get("gets") or [] if holder(h, k, g) == i); out = []
    for q in ps:
        if q.get("ssi") and e["ssi"] == "entered": out.append("a child on SSI" if q["age"] < 18 else "a spouse or partner on SSI" if q["id"] in ("a", "b") or q["id"] in pair else "a grown child or another adult on SSI")
        elif (q["age"] >= 19 or q["age"] == 18 and not q.get("student")) and q["id"] not in pair and ((q.get("wages") or 0) > 0 or (q.get("business") or 0) > 0 or (q.get("other") or 0) + (q.get("alimony_in") or 0) + (q.get("rental") or 0) + held(q["id"]) > 0):
            out.append("a working student" if q.get("student") and q["age"] < 21 and ((q.get("wages") or 0) > 0 or (q.get("business") or 0) > 0) else "an unmarried partner with income" if q["id"] in ("a", "b") and "partner" in h["kind"] + ("partner" if "unmarried" in h["kind"] or h["kind"] == "two parents" else "") else "another adult with income")
    return sorted(set(out))

def reasons(h):
    """By the entries alone: who makes the family keep main's grant next to a business loss. SSI counts only if it is entered. The head is the one entered, else the first of the oldest."""
    ps = h["people"]; e = h["entered"]; inside = {q["id"] for q in ps}
    if not any((q.get("wages") or 0) > 0 and (q.get("business") or 0) < 0 for q in ps): return []
    runs = next((q["id"] for q in ps if q["id"] == "a"), ps[0]["id"]); top = max(q["age"] for q in ps); head = runs if e["head"] else next(q["id"] for q in ps if q["age"] == top)
    pair = {head} | {q["id"] for q in ps if q.get("spouse") == head} | {q.get("spouse") for q in ps if q["id"] == head and q.get("spouse") in inside}
    most = dict(all=2, one=1, none=0)[e["ids"]]; link = {q["id"]: [x for x in q.get("parents") or [] if x in inside][:most] for q in ps}; youngest = min(q["age"] for q in ps)
    parent = lambda q: any(q["id"] in v for v in link.values()) or e["own"] and any(q["id"] in (k.get("parents") or []) for k in ps)
    cares = lambda q: e["head"] and q["id"] == runs or q.get("spouse") in inside or q["age"] >= 18 and parent(q) or not e["head"] and q["age"] == top and (q["age"] > youngest or q["age"] >= 18)
    school = lambda q: 5 <= q["age"] < 18 if e["school"] == "none" else not q.get("forgotten") and (14 <= q["age"] < 18 or 5 <= q["age"] < 18) and q.get("pupil", True) or bool(q.get("college")) and q["age"] < 18
    earns = lambda q: (q.get("wages") or 0) > 0 or (q.get("business") or 0) > 0
    could = lambda q: any(k is not q and (k["age"] < 18 or k.get("student")) and q["age"] - k["age"] >= 13 and not set(link[q["id"]]) & set(link[k["id"]]) and len(link[k["id"]]) < 2 for k in ps)
    held = lambda i: sum(g["amount"] for k in ps for g in k.get("gets") or [] if holder(h, k, g) == i); out = []
    for q in ps:
        if q.get("ssi") and e["ssi"] == "entered": out.append("a child on SSI" if q["age"] < 18 else "a spouse or partner on SSI" if q["id"] in ("a", "b") or q["id"] in pair else "a grown child or another adult on SSI")
        elif (q["age"] >= 19 or q["age"] == 18 and not q.get("student")) and q["id"] not in pair and ((q.get("wages") or 0) > 0 or (q.get("business") or 0) > 0 or (q.get("other") or 0) + (q.get("alimony_in") or 0) + (q.get("rental") or 0) + held(q["id"]) > 0):
            out.append("a working student" if q.get("student") and q["age"] < 21 and ((q.get("wages") or 0) > 0 or (q.get("business") or 0) > 0) else "an unmarried partner with income" if q["id"] in ("a", "b") and "partner" in h["kind"] + ("partner" if "unmarried" in h["kind"] or h["kind"] == "two parents" else "") else "another adult with income")
        elif q["id"] in pair: continue
        elif q["age"] == 18 and (earns(q) or (q.get("other") or 0) + (q.get("alimony_in") or 0) + (q.get("rental") or 0) + held(q["id"]) > 0) and (not (q.get("student") == "full" and e["school"] == "all") or cares(q) or could(q)): out.append("a pupil of 18 who could be a parent" if could(q) and not cares(q) and q.get("student") == "full" and e["school"] == "all" else "a parent of 18 in school with income" if parent(q) else "a pupil of 18 with income, full time not entered" if not cares(q) else "a spouse of 18 in school with income")
        elif q["age"] < 18 and earns(q) and (not school(q) or cares(q)): out.append("a child with wages, no school entered" if not cares(q) else "a married child with wages")
    return sorted(set(out))

def kept(h): return " and ".join(reasons(h)) or None

def kept_before(h): return " and ".join(x for x in reasons(h) if x != "a pupil of 18 who could be a parent") or None

def dependents(count, seed=20261402):
    d = DrawWa(seed); out = []
    for n in range(count):
        a = d.adult("a", .5, age=d.age(42, 60))
        for k in ("rental", "paid", "paid_for", "business"): a.pop(k, None)
        g = dict(id="g", age=d.age(21, 26), parents=["a"], ssi=True, incapacitated=True, other=d.dollars(320, .6, 30, 1000)); c = dict(id="y", age=g["age"] - (14 if d.yes(.8) else 13), parents=["a"])
        more = [dict(id="c0", age=d.age(6, 17), parents=["a"])] if d.yes(.35) else []
        for own in (False, True):
            out.append(dict(n=f"z{n}{'p' if own else 's'}", kind="the dependent's own child" if own else "sisters", part="young dependents", year=2026, told=False, good_cause=True, people=[dict(a), dict(g), dict(c, parents=["g"] if own else ["a"]), *[dict(m) for m in more]], returns=[[["a"], ["g", "y", *[m["id"] for m in more]]]],
                            entered=dict(ssi="entered", ids="none", support="parent", own=False, head=False, school="all", cash="person")))
    return out
