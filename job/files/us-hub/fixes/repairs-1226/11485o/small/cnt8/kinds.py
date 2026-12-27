"""Why main is right and the change isn't: which corrected entry gives the right amount."""
import collections, copy, json, pathlib, sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from mirror import model
from list54 import short


def ctx(d):
    return ("dependents entered" in d["case"]) and "not entered" not in d["case"].split(",")[-1], "title" in d or "couples entered" in d["case"]


def plausible(d):
    P = d["people"]
    return all(P[q]["age"] - p["age"] >= 14 for p in P.values() for q in p["parents"])


def fixes(d, version="new"):
    out = []
    dep, mu = ctx(d)
    def right(e, mu=mu): return model(e, version, dep, mu) in d["hand"]
    e = copy.deepcopy(d); e["entry"] = "marks"
    if right(e): out.append("mark the parents")
    e = copy.deepcopy(d); e["entry"] = "ids"
    if right(e): out.append("all parent ids")
    if any(p["support"] and p["support_for"] and p["support_for"] != [n] for n, p in d["people"].items()):
        e = copy.deepcopy(d)
        for n, p in d["people"].items():
            if p["support"] and p["support_for"]:
                for c in p["support_for"]:
                    e["people"][c]["support"] = e["people"][c]["support"] - (p["support"] if c == n else 0) + p["support"] / len(p["support_for"])
                if n not in p["support_for"]:
                    e["people"][n]["support"] -= p["support"]
                e["people"][n]["support_for"] = None
                for c in p["support_for"]:
                    e["people"][c]["support_for"] = None
        if right(e): out.append("support on the child it is for")
    if any(p["benefits"] and p["benefits_for"] for p in d["people"].values()):
        e = copy.deepcopy(d)
        for n, p in d["people"].items():
            if p["benefits"] and p["benefits_for"]:
                e["people"][p["benefits_for"]]["benefits"] += p["benefits"]; e["people"][n]["benefits"] = 0; e["people"][n]["benefits_for"] = None
        if right(e): out.append("benefits on the child they are for")
    if not mu and any(p["spouse"] for p in d["people"].values()) and right(d, True): out.append("enter the couple")
    return out or ["no entry"]


def tags(d):
    P, t = d["people"], []
    m = {n: p["age"] < (19 if p["student"] else 18) for n, p in P.items()}
    for n, p in P.items():
        own = [c for c in P if n in P[c]["parents"]]
        if p["support"] and p["support_for"] and any(c in p["support_for"] for c in own):
            if p["ssi"] and m[n]: t.append("minor parent on SSI, support for own baby")
            elif p["parents"] and p["ssi"]: t.append("grown parent on SSI in own parent's home, support for own child")
            elif p["parents"]: t.append("student parent, support for own child")
            elif any(q["ssi"] for q in P.values()): t.append("support on the parent, somebody on SSI")
        if p["benefits_for"]: t.append("child's benefit entered on the parent" + (" on SSI" if p["ssi"] else ""))
    return t or ["other"]


if __name__ == "__main__":
    data = json.load(open(HERE / "families.json"))
    new = json.load(open(sys.argv[1])) if len(sys.argv) > 1 else None
    main = json.load(open(HERE / "got-main.json"))
    c, rows = collections.Counter(), collections.defaultdict(list)
    n = 0
    for i, d in enumerate(data):
        if not plausible(d): continue
        n += 1
        g = new[i] if new else model(d, "new", *ctx(d))
        a, b = main[i] in d["hand"], g in d["hand"]
        c[a, b] += 1
        if a and not b:
            rows[d["kind"].split(":")[0], tuple(tags(d)), tuple(fixes(d))].append((g - main[i], main[i], g, d))
    print(n, "families | both right", c[True, True], "| only main right", c[True, False], "| only change right", c[False, True], "| neither", c[False, False])
    for k, v in sorted(rows.items(), key=lambda x: -len(x[1])):
        print(len(v), k, "difference a month", min(x[0] for x in v), "to", max(x[0] for x in v))
        for x in v[:3]:
            print("      ", x[1], "->", x[2], "hand", x[3]["hand"], short(x[3]), x[3]["returns"], x[3]["entry"], ctx(x[3]))
