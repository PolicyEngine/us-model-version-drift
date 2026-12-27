"""kinds_nd.py FOLDER | --draw N SEED: the counts inside each kind that keeps the repair, by what the entries show. A home counts in every kind that its entries fit.
FOLDER: the recorded amounts of a run of the model. --draw: the plain copy of the formulas on a larger draw."""
import collections, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); os.environ.setdefault("COUNT_STATE", "nd")
from law_nd import by_law
from sweep_homes import draw
from twin_nd import U, new


def kinds(h, k, y=2026):
    """What the entries show in month k (1 to 12): the kinds under (c)."""
    u = U(h, (y, k)); new(u, allowed=bool(h["entered"].get("settle") and h["good_cause"])); R = u.R; kids = [i for i in R if u.child[i]]; cts = [i for i in R if u.ct[i]]; got = []
    pair = any(sum(u.able[i] for i in cts if u.tax[i] == u.tax[j]) == 2 and not u.has_ids[j] for j in kids); support = any(u.gross_support) or any(u.paid)
    free = [u.age[i] for i in kids if not u.has_ids[i]]; ages = bool(free) and any(u.age[i] - max(free) < 15 if u.ct[i] else u.age[i] >= 18 and u.age[i] - min(free) >= 15 for i in R)
    if pair and not support and not ages and not any(u.has_ids[j] for j in kids): got.append("1 couple, no ids, no support")
    st = [i for i in R if u.step[i]]
    if st:
        full = not any(u.open_child(i) for i in st)  # an eligible child's empty second id can be the spouse's
        if not full: got.append("2 ids name one of two adults")
        if u.care > 0 and any(u.wages[i] > 0 for i in st): got.append("5 stepfamily, care costs")
        if full: got.append("- stepfamily, complete ids")
    if (st or any(u.outside)) and any(max(u.gross_support[i] - u.excl[i], 0) > 0 for i in R) and k >= 4: got.append("4 stepfamily or somebody outside, support received")
    if st and any(u.ssi[j] for j in kids) and any(not u.ssi[j] for j in kids) and not any(not u.ssi[j] and not (u.first[j] >= 0 and u.second[j] >= 0) for j in kids): got.append("7 child on SSI beside a common child")
    if u.minor_mother_and_left_out: got.append("6 minor mother with both her parents, a brother or sister left out")
    inside = [i for i in cts if not u.outside[i]]; known = len(inside) == 1 or not kids or (inside and all(u.linked(i) > 0 or u.step[i] for i in inside))
    if known and any(u.paid):
        al = any(u.p[i]["alimony_expense"] > 0 for i in R); cs = any(u.p[i]["child_support_expense"] > 0 for i in R)
        got.append("3 child support paid" if cs and not al else "3 alimony paid" if al and not cs else "3 both paid")
    return got


def rows(folder):
    load = lambda n: json.load(open(f"{folder}/{n}.json"))
    for h, m, b, r in zip(*(load(n) for n in ("homes", "main", "before", "repair"))):
        if h["kind"] == "anchor": continue
        part = {"s": "stepfamilies", "e": "every entry"}.get(str(h["n"])[0], "drawn")
        for k in (1, 4): yield part, h, k, m["months"][k - 1], r["months"][k - 1]


def drawn(n, seed):
    for h in draw(n, seed):
        for k in (1, 4): yield "drawn", h, k, U(h, (2026, k)).main(), new(U(h, (2026, k)))


if __name__ == "__main__":
    t = collections.defaultdict(lambda: [0, 0, 0, 0, 0, (0, "")]); left = collections.Counter()
    for part, h, k, a, b in (drawn(int(sys.argv[2]), int(sys.argv[3])) if sys.argv[1] == "--draw" else rows(sys.argv[1])):
        got = kinds(h, k)
        law = by_law(h, (2026, k))[0]; g0, g1 = abs(a - law), abs(b - law)
        if g1 > g0 + .5: left[part, k, "; ".join(x for x in got if x[0] != "-") or "NO KIND"] += 1
        for name in got:
            x = t[part, k, name]; x[0] += 1; x[1] += abs(a - b) > .5; x[2] += g1 < g0 - .5; x[3] += g1 > g0 + .5; x[4] += g0 < .5 <= g1
            if g1 > g0 + .5: x[5] = max(x[5], ((g1 - g0), f"home {h['n']}: main {a:.0f}, now {b:.0f}, law {law:.0f}"))
    for key, x in sorted(t.items()): print(f"{key[0]:13} {'January' if key[1] == 1 else 'April':8} {key[2]:34} homes {x[0]:6} move {x[1]:5} nearer {x[2]:5} further {x[3]:4} right->wrong {x[4]:4} ratio {x[2] / max(x[3], 1):6.1f}  worst month {x[5][0]:.0f} ({x[5][1]})")
    print("further, by the kinds that fit:"); [print("  ", v, k) for k, v in sorted(left.items(), key=str)]
