"""main and the change against law.py. Argument: the folder with the two result files."""
import collections, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from homes import KINDS, homes
from law import year_pay
R = {v: json.load(open(f"{sys.argv[1]}/{v}.json")) for v in ("main", "change")}; H = {str(h["no"]): h for h in homes()}
def table(reading, way):
    print(f"\n{way}, law by {reading}: kind | year | homes | paid by law | right on main, right now | moved | nearer | further | largest rise, largest fall, sum of the moves (dollars a year)")
    worse = []
    for year in (2025, 2026):
        total = collections.Counter()
        for kind in [*KINDS, "all"]:
            c = collections.Counter(); rise = fall = 0
            for n, h in H.items():
                if kind not in (h["kind"], "all"): continue
                w = year_pay(h, year, reading); a, b = (R[v][way][str(year)][n][0] for v in R)
                c["homes"] += 1; c["paid"] += w > 0; c["main"] += abs(a - w) < 0.5; c["now"] += abs(b - w) < 0.5; c["moved"] += a != b
                c["nearer"] += abs(b - w) < abs(a - w) - 0.005; c["further"] += abs(b - w) > abs(a - w) + 0.005; c["sum"] += b - a
                rise, fall = max(rise, b - a), min(fall, b - a)
                if kind == "all" and abs(b - w) > abs(a - w) + 0.005: worse.append((year, n, a, b, w))
            print(f"{kind} | {year} | {c['homes']} | {c['paid']} | {c['main']}, {c['now']} | {c['moved']} | {c['nearer']} | {c['further']} | {rise:.0f}, {fall:.0f}, {c['sum']:.0f}")
    return worse
worse = table("regulation", "entered")
for year, n, a, b, w in worse[:60]: print("  FURTHER", year, a, b, "law", w, H[n])
table("manual305_1", "entered")
off = [(y, n, R["change"]["entered"][str(y)][n][0], year_pay(h, y)) for y in (2025, 2026) for n, h in H.items() if abs(R["change"]["entered"][str(y)][n][0] - year_pay(h, y)) >= 0.5]
print("\nnow not at the hand amount:", len(off), collections.Counter(H[n]["kind"] for _, n, *_ in off))
seen = collections.Counter()
for y, n, b, w in off:
    seen[H[n]["kind"]] += 1
    if seen[H[n]["kind"]] <= 6: print("  OFF", y, "model", b, "law", w, H[n])
falls = [(y, n) for y in ("2025", "2026") for n in H if R["change"]["entered"][y][n][0] < R["main"]["entered"][y][n][0]]
print("\npayment falls:", len(falls))
for y, n in falls[:30]: print("  FALL", y, R["main"]["entered"][y][n][0], "->", R["change"]["entered"][y][n][0], "law", year_pay(H[n], int(y)), H[n])
print("\nSNAP, a year:")
for y in ("2025", "2026"):
    d = [R["change"]["entered"][y][n][1] - R["main"]["entered"][y][n][1] for n in H]; both = [sum(R["change"]["entered"][y][n]) - sum(R["main"]["entered"][y][n]) for n in H]
    print(y, "up", sum(x > 0 for x in d), "down", sum(x < 0 for x in d), "largest up, down", max(d), min(d), "| TANF and SNAP together: up", sum(x > 0.005 for x in both), "down", sum(x < -0.005 for x in both), "largest up, down", round(max(both), 2), round(min(both), 2))
    odd = [n for n, x in zip(H, d) if x and R["change"]["entered"][y][n][0] == R["main"]["entered"][y][n][0]]; print("  SNAP moves without TANF:", len(odd), odd[:5])
print("\nTwins, the same entries for another truth. 'college under half-time' and 'left school, entered' have the same entries; so have 'teenager in K-12, not entered' and 'left school, not entered'.")
def key(h): return json.dumps([h["county"], h["care"], h["told"], [[p["age"], p["wages"], p["business"], p["support"], p["alimony"], p["other"], p["source"], {"less": "left"}.get(p["school"], p["school"]) if h["told"] else ""] for p in h["people"]]])
for kind, other in (("college under half-time", "left"), ("left school, entered", "less"), ("teenager in K-12, not entered", "left"), ("left school, not entered", "k12")):
    apart = []
    for n, h in H.items():
        if h["kind"] != kind: continue
        t = {**h, "people": [{**p, "school": other} if p["age"] in (16, 17) else p for p in h["people"]]}; assert key(t) == key(h)
        a, b = year_pay(h, 2026), year_pay(t, 2026)
        if a != b: apart.append((n, a, b, R["main"]["entered"]["2026"][n][0], R["change"]["entered"]["2026"][n][0]))
    print(kind, "| twins that the law treats apart:", len(apart), "| moved by the change:", sum(x[3] != x[4] for x in apart), "| largest gap", max((abs(x[1] - x[2]) for x in apart), default=0), "| e.g. (home, law, law of the twin, main, now)", apart[:2])
for v in R:
    x = R[v]; d = [(y, n) for y in x["entered"] for n in H if x["entered"][y][n] != x["defaults"][y][n]]; t = [(y, n) for y, n in d if x["entered"][y][n][0] != x["defaults"][y][n][0]]
    print(f"\n{v}: with every default stored: {len(x['defaults']['2025']) + len(x['defaults']['2026'])} home-years, TANF apart {len(t)}, SNAP apart {len(d)}", [(y, n, x["entered"][y][n], x["defaults"][y][n], H[n]["kind"]) for y, n in d[:4]])
    w = [n for n in x["website"] if x["website"][n] != x["entered"]["2026"][n]]; wt = [n for n in w if x["website"][n][0] != x["entered"]["2026"][n][0]]
    print(f"{v}: defaults in the JSON: {len(x['website'])} homes, TANF apart {len(wt)}, SNAP apart {len(w)}", [(n, x["entered"]["2026"][n], x["website"][n]) for n in w[:4]])
    a = [n for n in x["alone"] if x["alone"][n] != x["entered"]["2026"][n]]; print(f"{v}: alone: {len(x['alone'])} homes, apart {len(a)}", a[:5], "| notes", list(x["notes"].items())[:6])
moved = lambda way, y: {n for n in H if R["main"][way][y][n][0] != R["change"][way][y][n][0]}
print("\nthe same homes move with the defaults stored:", all(moved("entered", y) == moved("defaults", y) for y in ("2025", "2026")), "| moved homes are all 'college part-time':", {H[n]["kind"] for y in ("2025", "2026") for n in moved("entered", y)})
