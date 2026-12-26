"""make.py <column: main|listed|hand|-> <out.yaml>: writes the named and the random families as YAML cases, and their data beside it."""
import json, pathlib, random, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from families import by_hand, case, fam, person as p
import named

HERE = pathlib.Path(__file__).resolve().parent
R = random.Random(13224)
pick, maybe = R.choice, lambda x: R.random() < x
MONEY = [50, 80, 100, 150, 200, 231, 240, 250, 290, 293, 300, 310, 400, 500]
WAGE = [150, 200, 250, 300, 420, 510, 700, 1000]


def style(F, own_only=()):
    """How the family is entered."""
    F["entry"] = R.choices(["none", "marks", "ids", "ids1", *[f"ids:{n}" for n in own_only]], [45, 15, 22, 6, *[6] * len(own_only)])[0]
    return F


def home():
    """A parent, small children and perhaps an older child."""
    a = R.randint(30, 52)
    P = dict(parent=p(a, ssi=maybe(.2), wages=pick(WAGE) if maybe(.15) else 0))
    small = [f"child{i}" for i in range(1 + maybe(.35))]
    for c in small:
        P[c] = p(R.randint(0, 16), parents=["parent"], ssi=maybe(.18))
    kind = pick(["none", "student18", "student19", "student19", "student19", "grown", "grown"])
    if kind != "none":
        o = p({"student18": 18, "student19": 19}.get(kind) or R.randint(18, 26), parents=["parent"], student=kind != "grown",
              ssi=maybe(.6 if kind == "grown" else .1))
        if maybe(.35):
            o["benefits"] = pick(MONEY)
        if maybe(.4 if o["ssi"] else .25):
            o["support"], o["support_for"] = pick(MONEY), ["older"]
        if o["student"] and maybe(.2):
            o["wages"] = pick(WAGE)
        o["disabled"] = kind == "grown" and o["ssi"] and maybe(.3)
        P["older"] = o
    if maybe(.45):
        who = small + (["older"] if kind.startswith("student") else [])
        P["parent"]["support"] = pick(MONEY)
        P["parent"]["support_for"] = [pick(small)] if maybe(.55) else who if maybe(.6) else [pick(who)]
    elif maybe(.12):
        P["parent"]["benefits"], P["parent"]["benefits_for"] = pick(MONEY), pick(small) if maybe(.4) else None
    elif maybe(.2):
        P[small[0]][pick(["support", "benefits"])] = pick(MONEY); P[small[0]]["support_for"] = [small[0]]
    R_ = [["parent", *small] + (["older"] if "older" in P else [])]
    if "older" in P and maybe(.35):
        R_ = [["parent", *small], ["older"]]
    return style(fam("home:" + kind, P, R_), ["older"] if "older" in P else [])


def couple():
    """Two parents of the same child."""
    b = pick([18, 19, 19, 19, 20, 22, 24, 30]); a = min(b + pick([0, 1, 2, 4, 5, 7, 7, 10, 14, 17, 18, 19, 22, 26]), 50)
    st, wed = b in (18, 19) and maybe(.8), maybe(.35)
    P = dict(parent=p(a, ssi=maybe(.08), spouse="partner" if wed else None, wages=pick(WAGE) if maybe(.12) else 0),
             partner=p(b, student=st, ssi=maybe(.08), spouse="parent" if wed else None, wages=pick(WAGE) if maybe(.2) else 0))
    if maybe(.45):
        P["partner"]["benefits"] = pick(MONEY)
    top = max(b - 14, 0) if maybe(.95) else max(b - 13, 0)
    kids = [f"child{i}" for i in range(1 + maybe(.2))]
    for c in kids:
        P[c] = p(min(R.randint(0, top), 12), parents=["parent", "partner"], ssi=maybe(.1))
    first, other = ("parent", "partner") if maybe(.75) else ("partner", "parent")
    R_ = [[first, other, *kids]] if (maybe(.6) or wed and maybe(.7)) else [[first, *kids], [other]]
    if len(R_) == 1 and P["parent"]["age"] >= P["partner"]["age"]:
        R_ = [["parent", "partner", *kids]]
    return style(fam("couple", P, R_), ["child0", "partner"])


def three():
    """A grandmother, her child who is a parent, and the baby."""
    m = pick([16, 17, 17, 18, 18, 19, 19, 19, 20, 22, 25, 26])
    M = p(m, parents=["grandmother"], student=m <= 17 and maybe(.8) or m in (18, 19) and maybe(.7), ssi=maybe(.4))
    if maybe(.55):
        M["support"], M["support_for"] = pick(MONEY), ["baby"]
    if maybe(.3):
        M["benefits"] = pick(MONEY)
    if maybe(.12):
        M["wages"] = pick(WAGE)
    M["disabled"] = m > 18 and M["ssi"] and maybe(.3)
    P = dict(grandmother=p(m + R.randint(17, 32), ssi=maybe(.08), wages=pick(WAGE) if maybe(.1) else 0), mother=M,
             baby=p(R.randint(0, max(m - 14, 1)), parents=["mother"], ssi=maybe(.06)))
    R_ = pick([[["grandmother", "mother", "baby"]]] * 3 + [[["grandmother", "baby"], ["mother"]]] + ([[["grandmother"], ["mother", "baby"]]] if m >= 18 else []))
    return style(fam("three", P, R_), ["mother", "baby"])


def carer():
    """A grandmother, or a brother or sister, who looks after a child without a parent at home."""
    if maybe(.6):
        P = dict(grandmother=p(R.randint(45, 72), ssi=maybe(.35), wages=pick(WAGE) if maybe(.1) else 0), child0=p(R.randint(0, 16), ssi=maybe(.1)))
        if maybe(.5):
            o = p(pick([18, 19, 19, 21]), ssi=maybe(.2)); o["student"] = o["age"] < 20 and maybe(.8)
            if maybe(.4):
                o["benefits"] = pick(MONEY)
            P["older"] = o
        if maybe(.4):
            P["grandmother"]["support"], P["grandmother"]["support_for"] = pick(MONEY), ["child0"]
        R_ = [["grandmother", *[n for n in P if n != "grandmother"]]] if maybe(.7) or "older" not in P else [["grandmother", "child0"], ["older"]]
    else:
        P = dict(older=p(pick([19, 19, 20, 24]), wages=pick(WAGE) if maybe(.3) else 0), child0=p(R.randint(5, 16)))
        P["older"]["student"] = P["older"]["age"] == 19 and maybe(.8)
        if maybe(.4):
            n = pick(["older", "child0"]); P[n]["support"], P[n]["support_for"] = pick(MONEY), ["child0"]
        R_ = [["older", "child0"]] if maybe(.6) else [["older"], ["child0"]]
    F = fam("carer", P, R_); F["entry"] = "none"
    return F


def partner():
    """A parent, the parent's child, and a partner who isn't the child's parent. They aren't married."""
    a = R.randint(24, 45); b = pick([19, 19, 19, 22, 28, 40])
    P = dict(parent=p(a, ssi=maybe(.1), wages=pick(WAGE) if maybe(.1) else 0), child0=p(R.randint(0, min(a - 17, 14)), parents=["parent"], ssi=maybe(.1)), partner=p(b, student=b == 19 and maybe(.85)))
    if maybe(.35):
        P["partner"]["benefits"] = pick(MONEY)
    if maybe(.35):
        P["parent"]["support"], P["parent"]["support_for"] = pick(MONEY), ["child0"]
    R_ = [["parent", "partner", "child0"]] if maybe(.4) else [["parent", "child0"], ["partner"]]
    return style(fam("partner", P, R_), [])


def birthday():
    """Somebody turns 18 or 19 in April."""
    day = pick([1, 2, 13, 13, 30])
    if maybe(.6):
        b = p(19, student=True, march=18, day=day, wages=pick([0, 300, 420, 510, 510, 700]), benefits=pick(MONEY) if maybe(.2) else 0)
        P = dict(parent=p(R.randint(20, 40), wages=pick(WAGE) if maybe(.1) else 0), partner=b, child0=p(R.randint(0, 5), parents=["parent", "partner"], ssi=maybe(.1)))
        if maybe(.2):
            P["parent"]["spouse"], b["spouse"] = "partner", "parent"
        R_ = pick([[["parent", "partner", "child0"]], [["parent", "child0"], ["partner"]], [["partner", "child0"], ["parent"]], [["partner", "child0"], ["parent"]]])
        return style(fam("birthday:parent", P, R_), ["child0"])
    st = maybe(.7)
    b = p(19 if st else 18, student=st, march=18 if st else 17, day=day, parents=["parent"], wages=pick([0, 0, 300, 510]) if st else 0, ssi=maybe(.1))
    P = dict(parent=p(R.randint(36, 50)), older=b)
    if maybe(.7):
        P["child0"] = p(R.randint(0, 14), parents=["parent"], ssi=maybe(.1))
    R_ = [["parent", *[n for n in P if n != "parent"]]]
    return style(fam("birthday:child", P, R_), ["older"])


def main():
    column, out = sys.argv[1], sys.argv[2]
    data, text = [], ["# Invented Florida families, April 2026. The expected amounts are worked out by hand rules."]
    col = {"main": 2, "listed": 3}.get(column)
    for title, rows, dep in (("Named families", named.A, False), ("Named families with dependents entered", named.B, True)):
        fams = [r[1] for r in rows]
        want = [r[col] if col else (by_hand(r[1])[0]) for r in rows]
        text.append(case(title, fams, want, len(data), True, dep))
        data += [dict(F, title=r[0], hand=by_hand(F), main=r[2], listed=r[3], reader=r[4], case=title) for F, r in zip(fams, rows)]
    for number in range(12):
        mu, dep = number % 2 == 0, number % 4 < 2
        fams = []
        while len(fams) < 460:
            F = R.choices([home, couple, three, carer, partner, birthday], [38, 20, 20, 6, 6, 10])[0]()
            fams.append(F)
        title = f"Random families {number + 1}, " + ("couples entered" if mu else "couples not entered") + ", " + ("dependents entered" if dep else "dependents not entered")
        text.append(case(title, fams, [by_hand(F)[0] for F in fams], len(data), mu, dep))
        data += [dict(F, hand=by_hand(F), case=title, mu=mu, dep_entered=dep) for F in fams]
    pathlib.Path(out).write_text("\n".join(text))
    (HERE / "families.json").write_text(json.dumps(data))
    print(len(data), "families,", len(set(json.dumps({k: d[k] for k in ("people", "returns", "entry", "mu")} | {"d": d.get("dep_entered")}, sort_keys=True) for d in data)), "different; readers' by hand differs:",
          [(d["title"], d["hand"], d["reader"]) for d in data if d.get("title") and d["reader"] is not None and d["reader"] not in d["hand"]])


if __name__ == '__main__':
    main()
