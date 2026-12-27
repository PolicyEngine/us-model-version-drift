"""This round's own draws: somebody under 18 who files alone, and two grandparents who raise a grandchild. The rules are the ones in own.py."""
import copy
import own
from own import Home, R, chance, pick


def alone():
    """The minor is the parent's child, a relative for whom the parent or caretaker is responsible, or a cousin for whom nobody is."""
    who = pick("mother", "mother", "mother", "mother on SSI", "grandmother", "both parents"); h = Home(f"minor files alone, {who}"); a = R.randint(35, 57)
    M = h.add(a, "m", ssi=who == "mother on SSI", wages=0 if who == "mother on SSI" else pick(0, 0, 0, 300, 641.25), assets=pick(0, 0, 0, 1000, 2900)); H = None
    raised = who == "grandmother"
    if who == "both parents":
        H = h.add(max(30, a + R.randint(-8, 8)), pick("m", "h"), wages=pick(0, 0, 400), assets=pick(0, 0, 1000))
        if chance(.6): h.wed(M, H)
        if H not in h.f["taxes"]["m"]: h.f["kind"] += " on two returns"
    k = h.add(R.randint(1, 14), "m", parents=[] if raised else [M, H] if H is not None else [M], **(dict(care=M) if raised else {}))
    h.ids(k, "both" if raised or H is not None else pick("one", "one", "both")); far = (h.f["people"][k]["id1"], h.f["people"][k]["id2"])
    if not raised and chance(.35): c = h.add(R.randint(1, 17), "m", parents=[M]); h.ids(c, pick("one", "both"))
    n = pick(1, 1, 1, 2); together = n == 2 and chance(.4)
    for q in range(n):
        truth = pick("child", "child", "in care", "nobody's"); school = chance(.6)
        s = h.add(R.randint(13, 17), "s0" if together else f"s{q}", parents=[M] if truth == "child" and not raised else [], wages=0 if school else pick(0, 800, 2000, 2700, 3300), k12=school,
                  support=pick(0, 0, 0, 0, 0, 2400, 7200), assets=pick(0, 0, 0, 1000, 1400, 2000, 2750, 2750.01, 2900, 3000, 3000.01), **(dict(care=M) if truth == "in care" or raised and truth == "child" else {}))
        mode = pick("none", "none", "one", "other", "both") if truth == "child" and not raised else pick("none", "none", "one", "both"); h.ids(s, mode)
        if raised and truth == "child" and chance(.6): h.f["people"][s]["id1"], h.f["people"][s]["id2"] = far; mode = "brother by ids"
        h.f["kind"] += f"; {truth}, ids {mode}"
    if not raised and chance(.25) and a > 37: g = h.add(R.randint(18, a - 17), "g", parents=[M], wages=pick(0, 0, 900, 2000), assets=pick(0, 0, 1000, 2900)); h.ids(g, "one"); h.f["kind"] += "; grown child"
    if chance(.2): h.add(R.randint(30, 50), "u", wages=pick(0, 0, 900, 2000), assets=pick(0, 0, 1000, 2900)); h.f["kind"] += "; uncle"
    f = h.end(pick(.0, .0, 1)); f["kind"] += "; counts" if f["people"][M]["own"] else ""; return f


def couple():
    """Two grandparents choose who joins. The kind says what the two have."""
    h = Home("two grandparents raise a grandchild"); a = R.randint(40, 59); b = min(59, max(36, a + R.randint(-8, 8)))
    money = lambda: dict(wages=pick(0, 0, 0, 400, 641.25, 700, 1500), assets=pick(0, 0, 1000, 2000, 2750, 2750.01, 2900, 3000, 3000.01))
    G = h.add(a, "g", **money()); H = h.add(b, "g", **money()); h.wed(G, H)
    for _ in range(pick(1, 1, 2)): c = h.add(R.randint(0, 17), "g", care=G); h.ids(c, "both")
    if chance(.2): u = h.add(R.randint(18, 24), "u", wages=pick(0, 0, 900), assets=pick(0, 0, 1000, 2900)); h.f["kind"] += "; somebody grown"
    f = h.end(); f["choice"] = [G, H]; return f


def laws(f):
    """The lawful amounts: one answer, or with two grandparents one for each choice of the caretaker."""
    if "choice" not in f: return [own.law(f)] * 2
    out = []
    for j in f["choice"]:
        g = copy.deepcopy(f)
        for p in g["people"]:
            if "care" in p: p["care"] = j
        out.append(own.law(g))
    return out


def homes():
    R.seed(12271393); out = []
    for make, n in ((alone, 4000), (couple, 1500)):
        k = 0
        while k < n:
            f = make(); f["maker"] = "this round: " + make.__name__
            if len(f["people"]) <= 8: out.append(f); k += 1
    return out
