"""On a GitHub runner: stepfamilies in which both spouses earn and care costs something, on a grid of wages. The grant stays main's, so this compares main's
rules (a plain copy) with the lawful grant for each payer, over the calendar year. Prints the largest yearly gap in each direction for each kind of home."""
import os, pathlib, sys
from multiprocessing import Pool
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); os.environ["COUNT_STATE"] = "nd"
from law_nd import by_law
from twin_nd import U, new
HERS = (1, 20, 60, 100, 140, 180, 240, 300, 400, 600, 800, 1000, 1300, 1700); CARE = (100, 200, 300, 380, 500, 700, 900)


def one(item):
    y, first, kids, care, hers, w = item
    people = [dict(id="a", age=30, spouse="b", wages=hers), dict(id="b", age=32, spouse="a", wages=w), *[dict(id=f"c{i}", age=9 - 3 * i, parents=p) for i, p in enumerate(kids)]]
    h = dict(n=1, kind="grid", people=people, returns=[[["a", "b"], [f"c{i}" for i in range(len(kids))]]], good_cause=True, entered=dict(ids="all", away=True, for_parent=False, exclusion=True, parent_flag=True, student=True), extra={})
    paid = lambda m, by: {**h, "care": {"amount": care, "by": by}} if m >= first else h; out = {}
    a = [U(paid(m, None), (y, m)).main() for m in range(1, 13)]; b = [new(U(paid(m, "a"), (y, m))) for m in range(first, 13)]
    for by in "ab":
        law = [float(by_law(paid(m, by), (y, m))[0]) for m in range(1, 13)]
        out[by] = (sum(a) - sum(law), sum(a), sum(law))
    return item, out, b != a[first - 1:]


if __name__ == "__main__":
    KIDS = {"1 child": [["a"]], "2 children, both hers": [["a"], ["a"]], "2 children, hers and a common one": [["a"], ["a", "b"]], "3 children of hers": [["a"]] * 3}
    grid = [(y, first, KIDS[k], c, x, w) for y, first in ((2026, 1), (2026, 4), (2027, 1)) for k in KIDS for c in CARE for x in HERS for w in (*range(20, 4500, 20),)]
    name = {str(v): k for k, v in KIDS.items()}; top = {}; other = 0
    with Pool(4) as pool:
        for (y, first, kids, care, hers, w), out, differs in pool.imap(one, grid, chunksize=500):
            other += differs
            for by, (gap, a, law) in out.items():
                for c in (care, "any"):
                    for sign, v in (("too high", gap), ("too low", -gap)):
                        k = (y, "care from " + ("January" if first == 1 else "April"), name[str(kids)], f"care {c}", "she pays" if by == "a" else "he pays", sign)
                        if v > top.get(k, (0,))[0]: top[k] = (round(v), "she", hers, "he", w, "care", care, "main", round(a), "law", round(law))
    print(len(grid), "homes; the new copy differs from main's in", other); [print("  ", " | ".join(map(str, k)), v) for k, v in sorted(top.items(), key=str) if "any" in k[3] or k[3] in ("care 380", "care 700")]
