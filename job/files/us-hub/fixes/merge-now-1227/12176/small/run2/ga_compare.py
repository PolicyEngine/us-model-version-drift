import ga_homes as K


def show(R):
    print("##### main, earlier commit, new commit, law | how much further from the law than main")
    for h in K.limit_homes():
        m, o, n = (R[f"{t} limits"][h["id"]]["grant"] for t in ("main", "old", "new")); w = K.law(h)
        print("     ", h["id"], m, o, n, w, "|", round(abs(n - w) - abs(m - w), 2), R["new limits"][h["id"]]["aid"])
    return R["old limits"] != R["new limits"]
