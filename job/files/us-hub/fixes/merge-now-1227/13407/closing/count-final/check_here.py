import collections, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from homes import by_hand, draw, situation
from sweep_homes_ms import true_home
from law import by_law
bad = 0
for h, y, amount in by_hand():
    got = by_law(true_home(h), (y, 1))[0]
    if got != amount: bad += 1; print("BY HAND", amount, "PROGRAM", got, h["n"])
hs = draw(); print(len(by_hand()), "by hand,", bad, "differ;", collections.Counter(h["kind"] for h in hs).most_common())
got = [by_law(true_home(h), (2026, 1))[0] for h in hs]; print("a grant by law", sum(x > 0 for x in got) / len(got))
s = situation([h for h in hs if h["payee"] == "entered"][:3], 2026); print(next(iter(s["people"].items())))
