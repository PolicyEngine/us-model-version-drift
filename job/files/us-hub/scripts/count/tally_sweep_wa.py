"""tally_sweep_wa.py FOLDER (or FOLDER:search, the wider draw for rare kinds, in which only homes that move by $1 or more are kept): compares the grant on main and with the repair to the grant by law, for Washington's made-up homes. Writes FOLDER/tally.json and prints tables.
Right on main means less than $1 off, because main pays cents. January: new applicants. November: enrolled families. Year: January as applicants, then eleven months with aid."""
import collections, json, os, pathlib, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from law_wa import Home, by_law
from sweep_homes_wa import results, true_home

WHERE, _, PART = sys.argv[1].partition(":"); D = pathlib.Path(WHERE); PART = PART and PART + "-"; homes, main, repair = (results(D, PART + n) for n in ("homes", "main", "repair")); CENT = .995
WAYS = ["right, right", "right, wrong", "wrong, right", "wrong, nearer", "wrong, further", "wrong, as far"]
READINGS = dict(manual=dict(ssi_child="manual"), anyone_on_ssi_counts=dict(ssi_size="anyone"), support_counts=dict(support="counts"), support_of_the_parent=dict(owner="parent", support="counts"), all_in=dict(choice="all"), only_spouses=dict(difference="spouses"))


def way(m, r, l):
    a, b = [abs(x - z) for x, z in zip(m, l)], [abs(y - z) for y, z in zip(r, l)]
    if all(x < CENT for x in a): return "right, right" if all(x < CENT for x in b) else "right, wrong"
    if all(x < .005 for x in b): return "wrong, right"
    d = sum(b) - sum(a)
    return "wrong, nearer" if d < -.005 else "wrong, further" if d > .005 else "wrong, as far"


def kinds(raw, h, month=1):
    """What stays open in the description (OPEN), what it names under the changes (NAMED) and what it doesn't name (NOT NAMED), by what is true (h) and how it is entered (raw)."""
    e, p, L = raw["entered"], {q["id"]: q for q in h["people"]}, Home(h, (2026, month)); got = set()
    kids = [i for i in p if L.child(i)]; parents = {x for i in kids for x in L.parents(i)}; near = parents | {L.mate(x) for x in parents} - {None}; sick = [i for i in p if L.ssi(i)]; grown = [i for i in p if not L.minor(i)]
    has = lambda i: p[i].get("other") or p[i].get("wages") or max(p[i].get("business") or 0, 0); held = [(g["for"], g["to"]) for q in p.values() for g in q["gets"]]; filers = {x for f, _ in raw["returns"] for x in f}
    raisers = {p[k].get("caretaker") for k in kids} - {None}
    if any(q.get("pregnant") and L.mate(q["id"]) and not L.kids_of(q["id"]) for q in p.values()) and not kids: got.add("OPEN pregnant with a spouse, no child")
    if any(q.get("rental") for q in p.values()): got.add("OPEN a rental loss")
    if any(18 <= p[i]["age"] <= 20 and p[i].get("student") and i not in kids for i in p) and any(L.minor(k) for k in kids): got.add("OPEN a student of 18 to 20 who doesn't qualify, next to a younger child")
    if any(i in kids and (has(i) and (p[i].get("other") or not p[i].get("pupil", True)) or any(f == i for f, _ in held)) for i in sick): got.add("OPEN a child on SSI with income")
    if any(i in kids for i in sick) and any(has(x) for x in near): got.add("OPEN a child on SSI, a parent has income")
    if any(x in sick and y not in sick and y != x and L.mate(x) != y and has(y) for k in kids for x in L.parents(k) for y in L.parents(k)): got.add("OPEN a second parent with income, not married to the parent on SSI")
    if any(i not in kids and i not in near and i in filers and has(i) for i in sick): got.add("OPEN another adult on SSI with other income")
    if any(i in near and p[i]["age"] >= 21 and i not in filers and not e["own"] and (e["ids"] == "none" or not any(i in L.parents(k)[:1 if e["ids"] == "one" else 2] for k in kids)) for i in sick): got.add("NAMED a dependent parent of 21 or older on SSI, not entered as a parent")
    if not e["head"] and any(i not in filers and p[i]["age"] >= 21 and i not in near and p[i]["age"] == max(q["age"] for q in p.values()) and has(i) for i in sick): got.add("NAMED a dependent grandparent on SSI is the oldest, no head entered")
    if sick and any(f in kids and to not in kids and f not in sick for f, to in held): got.add("NAMED somebody on SSI, support for a child entered on an adult")
    if sick and any(f in kids and to in kids and f not in sick for f, to in held): got.add("NOT NAMED somebody on SSI, support entered on the child")
    if any(p[i]["age"] <= 20 and p[i].get("student") and i not in filers for i in p if not L.minor(i)): got.add({"all": "NAMED a student of 18 to 20, attendance entered", "none": "NAMED a student of 18 to 20, attendance entered nowhere", "some": "NAMED a student of 18 to 20, attendance forgotten for this one"}[e["school"]])
    if any((q.get("business") or 0) < 0 for q in p.values()): got.add("CHANGED a business loss")
    if any(i in sick and p[i].get("savings") for i in p) and sum(q.get("savings") or 0 for q in p.values()) > 12000: got.add("CHANGED savings of somebody on SSI" + (", entered for the family" if e["cash"] == "unit" else ""))
    if any(i in near for i in sick): got.add("SSI a parent or stepparent")
    if any(i in kids for i in sick): got.add("SSI a child")
    if any(i in raisers for i in sick): got.add("SSI a relative who raises a child")
    if any(i not in near and i not in kids and i not in raisers for i in sick): got.add("SSI another grown-up or a grown child")
    if any(q.get("paid") for i, q in p.items() if i in sick): got.add("NOT NAMED somebody on SSI pays support")
    if any(q.get("paid") for i, q in p.items()): got.add("NOT NAMED support paid")
    if any(i not in near and i not in kids and i not in raisers and L.mate(i) not in raisers for i in p) and kids: got.add("NOT NAMED another grown-up counts in the unit")
    if raisers and not all(i in sick for i in raisers): got.add("NOT NAMED a relative not on SSI raises a child")
    if any(L.minor(i) for i in parents): got.add("NOT NAMED a parent under 18")
    if any(k in kids and k not in sick and (p[k].get("other") or not p[k].get("pupil", True) and has(k)) for k in p): got.add("CHANGED a child in the unit with income")
    if any(q.get("alien") for q in p.values()): got.add("NOT NAMED somebody without an eligible status")
    if any(q.get("newcomer") for q in p.values()): got.add("SFA by status")
    if h.get("care"): got.add("NOT NAMED care costs")
    if sick and len(sick) < len(p) and all(q.get("alien") for i, q in p.items() if i not in sick): got.add("NOT NAMED only somebody on SSI has an eligible status")
    if held: got.add("support received")
    return got


rows = []; add = lambda a, b: [round(x + y, 2) for x, y in zip(a, b)]
for h, m, r in zip(homes, main, repair):
    if h["kind"] == "anchor": continue
    assert m["ssi"] == r["ssi"], h["n"]
    t = true_home(h, m["ssi"]); law = [by_law(t, (2026, k))[1] for k in range(1, 13)]
    rows.append(dict(n=h["n"], kind=h["kind"], home=h, true=t, main=m["tanf"], repair=r["tanf"], main_all=add(m["tanf"], m["sfa"]), repair_all=add(r["tanf"], r["sfa"]), law=[sum(n[4] for n in x if n[3] == "TANF") for x in law], law_all=[sum(n[4] for n in x) for x in law]))


def tally(rows, months, tail=""):
    c, w, moved = collections.Counter(), collections.Counter(), []
    for x in rows:
        m, r, l = ([x[k + tail][i] for i in months] for k in ("main", "repair", "law")); x["way"] = v = way(m, r, l); c[v] += 1; x["change"] = sum(abs(a - b) for a, b in zip(m, r)); w[v] += x["change"]
        x["gain"] = sum(abs(a - z) - abs(b - z) for a, b, z in zip(m, r, l)); x["most"] = max(abs(a - b) for a, b in zip(m, r))
        if x["change"] > .005: moved.append(x)
    part = lambda s: dict(moved=len(s), nearer=sum(x["gain"] > .005 for x in s), now_right=sum(x["way"] == "wrong, right" for x in s), further=sum(x["gain"] < -.005 for x in s), as_far=sum(abs(x["gain"]) <= .005 for x in s), right_to_wrong=sum(x["way"] == "right, wrong" for x in s),
                          right_to_wrong_over_1000=sum(x["way"] == "right, wrong" and x["change"] * 12 / len(months) > 1000 for x in s), dollars_nearer=round(sum(x["gain"] for x in s if x["gain"] > 0)), dollars_further=round(-sum(x["gain"] for x in s if x["gain"] < 0)))
    error = lambda k: round(sum(abs(x[k + tail][i] - x["law" + tail][i]) for x in rows for i in months))
    return moved, part, dict(ways={k: c[k] for k in WAYS}, dollars_moved={k: round(w[k]) for k in WAYS}, all=part(moved), a_dollar_or_more=part([x for x in moved if x["most"] >= .995]), up=sum(sum(x["repair" + tail][i] - x["main" + tail][i] for i in months) > 0 for x in moved), error_main=error("main"), error_repair=error("repair"))


if __name__ == "__main__":
    out = {"homes": len(rows)}
    for label, months in (("January", [0]), ("November", [10]), ("year", list(range(12)))):
        tags = {x["n"]: kinds(x["home"], x["true"], months[-1] + 1) for x in rows}
        for tail in ("", "_all"):
            moved, part, t = tally(rows, months, tail); big = [x for x in moved if x["most"] >= .995]; out[label + (" with SFA" if tail else "")] = t
            print("=====", label, "TANF and SFA" if tail else "TANF"); print(json.dumps(t))
            if tail: continue
            t["kinds"] = {k: dict(homes=sum(k in s for s in tags.values()), **part([x for x in big if k in tags[x["n"]]])) for k in sorted({k for s in tags.values() for k in s})}
            t["by_home"] = {k: dict(homes=sum(x["kind"] == k for x in rows), **part([x for x in big if x["kind"] == k])) for k in sorted({x["kind"] for x in rows})}
            t["wrong_now"] = [x["n"] for x in moved if x["way"] == "right, wrong"]
            for name in ("kinds", "by_home"):
                print("--", name, "[homes; of those that move by $1 or more: moved, nearer, exactly right, further, as far, right on main and wrong now, of these over $1,000 a year]"); [print("  ", k, "|", list(v.values())[:8]) for k, v in t[name].items()]
    print("===== the same homes under other readings of the law, moves of $1 or more")
    for name, how in READINGS.items():
        for label, month in (("January", 1), ("November", 11)):
            again = [dict(x, law=[sum(n[4] for n in by_law(x["true"], (2026, month), how)[1] if n[3] == "TANF")] * 12) for x in rows if abs(x["main"][month - 1] - x["repair"][month - 1]) >= .995]
            t = out[f"{label}, {name}"] = tally(again, [month - 1])[2]["all"]; print("  ", label, name, t)
    print("===== homes where the model works SSI out: if nobody gets it after all (no application), moves of $1 or more")
    for label, month in (("January", 1), ("November", 11)):
        again = [dict(x, law=[sum(n[4] for n in by_law(true_home(x["home"], [[0] * 12] * len(x["home"]["people"])), (2026, month))[1] if n[3] == "TANF")] * 12) for x in rows if x["home"]["entered"]["ssi"] == "worked out" and abs(x["main"][month - 1] - x["repair"][month - 1]) >= .995]
        t = out[f"{label}, worked-out SSI isn't paid"] = tally(again, [month - 1])[2]["all"]; print("  ", label, t)
    json.dump(out, open(D / f"{PART}tally.json", "w"), indent=1)
