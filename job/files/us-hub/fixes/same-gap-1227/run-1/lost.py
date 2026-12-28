"""Which entries run 2 found right before and wrong now, as rules read off its log. The totals must be the log's: 248, 76, 112, 112."""
def wccc(f, e):
    p = f["people"]; pupil = next(k for k, (a, x) in p.items() if x.get("is_in_k12_school")); other = "MX"[pupil == "M"]
    if f["law"] != 9000 or not f["own"].get(pupil): return False
    named = {"none": [], "mother only": ["M"], "father only": ["X"]}.get(e["ids"], [k for k in f["parents"]["C"] if k])
    if e["ids"] == "everybody's" and "X" in f["parents"].get("M", ()): named = [*named, "X"]
    par = lambda k: k in e["counts"].split("+") or k in named
    mine = next(g for g in e["_groups"] if pupil in g)
    filer = pupil not in e["_dependents"] and (e["roles"] == "full" or (p[pupil][0] >= 18 and (other not in mine or e["units"] == "shared")))
    return filer and par(other) and not par(pupil)
def il(f, e):
    t = f["label"]
    if t.startswith("unmarried parents, child 4; mother 4800"):
        return e["returns"] == "one return, M is a dependent" and e["counts"] in ("none", "X") and e["ids"] in ("none", "father only")
    if t.startswith("grandmother") and "at college" in t and "grandmother 16000" not in t:
        return e["returns"].startswith("one return") and e["counts"] in ("none", "X") and e["ids"] == "none"
    return False
def ms(f, e):
    return f["kind"] == "couple" and "stepfather" in f["label"] and f["people"]["X"][1].get("employment_income", 0) >= 10800 and e["ids"] == "both of the child" and e["units"] != "shared" and not (e["returns"] == "joint return" and e["units"] == "left out")
def dc(f, e):
    return f["label"].startswith("grandmother 59 with 459") and e["ids"] in ("none", "mother only") and e["returns"] in ("one return, nothing said about the other adult", "two returns, children with X")
RULES = {11624: wccc, 11609: il, 13192: ms, 13248: dc}
