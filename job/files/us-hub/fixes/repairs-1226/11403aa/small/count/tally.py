"""tally.py FOLDER OUT: the counts from the recorded amounts of a run (homes, main, before, repair). Writes numbers.json and at most 200 losers."""
import collections, json, os, sys
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); os.environ["COUNT_STATE"] = "nd"
from kinds_nd import kinds
from law_nd import by_law
from twin_nd import U, new
MONTHS = (1, 4, 8, 11); ALL = (3, 4, 5)  # letters
part = lambda n: {"s": "stepfamilies", "e": "every fact entered", "f": "random homes, every id", "k": "k " + n.split("-")[0][1:], "o": "second id empty for one child", "p": "support for a parent on SSI, partner", "v": "savings near the limit"}.get(n[0], "drawn")


def one(row):
    h, a, b, r = row; out = []; n = str(h["n"]); full = n[0] in "opv"
    months = range(1, 13) if full else MONTHS
    for k in months:
        l = by_law(h, (2026, k))[0]; got = [g for g in kinds(h, k) if g[0] != "-"]; allowed = bool(h["entered"].get("settle") and h["good_cause"])
        copy = new(U(h, (2026, k)), allowed=allowed) if n[0] != "v" else r[k - 1]; m = U(h, (2026, k)).main() if n[0] != "v" else a[k - 1]
        out.append((k, a[k - 1], b[k - 1], r[k - 1], l, got, abs(copy - r[k - 1]) > .5, abs(m - a[k - 1]) > .5))
    return n, h["kind"], out


if __name__ == "__main__":
    D, OUT = sys.argv[1:3]; L = lambda n: json.load(open(f"{D}/{n}.json"))
    rows = [(h, m["months"], b["months"], r["months"]) for h, m, b, r in zip(*(L(n) for n in ("homes", "main", "before", "repair"))) if h["kind"] != "anchor"]
    t = collections.defaultdict(collections.Counter); gaps = collections.Counter(); kin = collections.defaultdict(collections.Counter); sub = collections.defaultdict(collections.Counter)
    back = collections.defaultdict(collections.Counter); none = collections.Counter(); off = collections.Counter(); show = []; new_worse = collections.Counter()
    with Pool(4) as pool:
        for (h, *_), (n, kind, out) in zip(rows, pool.imap(one, rows, chunksize=200)):
            p = part(n); year = collections.Counter()
            for k, a, b, r, l, got, d1, d2 in out:
                off["months"] += 1; off["copy"] += d1; off["copy of main"] += d2
                x, y, z = abs(a - l), abs(r - l), abs(b - l); year["x"] += x; year["y"] += y; year["z"] += z
                for c in (t[p, k], *([sub[kind, k]] if n[0] in "opv" else [])):
                    c["both" if x < .5 and y < .5 else "now" if y < .5 else "main" if x < .5 else "neither"] += 1; c["nearer"] += y < x - .5; c["further"] += y > x + .5
                gaps[p, k, "main"] += x; gaps[p, k, "now"] += y
                c = back[p, k]; c["changed"] += abs(b - r) > .5; c["back to main"] += abs(b - r) > .5 and abs(r - a) < .5; c["right before, not now"] += z < .5 <= y; c["right now, not before"] += y < .5 <= z; c["further than before"] += y > z + .5; c["nearer than before"] += y < z - .5
                for g in got: c = kin[p, k, g]; c["nearer"] += y < x - .5; c["further"] += y > x + .5; c["right on main"] += x < .5 <= y
                if y > x + .5: none[p, k, "; ".join(got) or "NO KIND"] += 1
                if x < .5 <= y: none[p, k, "right only on main: " + ("; ".join(got) or "NO KIND")] += 1
                if (y > x + .5 or x < .5 <= y) and not got: show.append((n, kind, k, a, b, r, l))
            if n[0] in "opv":
                c = sub[kind, "year"]; c["nearer"] += year["y"] < year["x"] - .5; c["further"] += year["y"] > year["x"] + .5; c["same"] += abs(year["y"] - year["x"]) <= .5; c["home changed"] += any(abs(b - r) > .5 for _, a, b, r, *_ in out); c["home back to main"] += any(abs(b - r) > .5 and abs(r - a) < .5 for _, a, b, r, *_ in out)
            else: t[p, "homes"]["back to main in one of the four months"] += any(abs(b - r) > .5 and abs(r - a) < .5 for _, a, b, r, *_ in out)
    print("the copy:", dict(off))
    for name, table in (("counts", t), ("kinds of home", sub), ("since the last commit", back), ("kinds", kin)):
        print("==", name)
        for key, c in sorted(table.items(), key=str): print("  ", key, dict(c))
    print("== further or right only on main, by the kinds that fit"); [print("  ", v, k) for k, v in sorted(none.items(), key=str)]
    print("== without a kind", len(show)); [print("  ", x) for x in show[:60]]
    s = lambda c: {"|".join(map(str, k)) if isinstance(k, tuple) else k: (dict(v) if isinstance(v, dict) else v) for k, v in c.items()}
    json.dump(dict(off=dict(off), t=s(t), sub=s(sub), back=s(back), kinds=s(kin), none=s(none), gaps=s(gaps), losers=show[:200]), open(f"{OUT}/numbers.json", "w"), indent=0)
