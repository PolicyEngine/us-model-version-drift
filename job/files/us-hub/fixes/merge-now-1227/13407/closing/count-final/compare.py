"""Main, the change before and after the repairs, and the law, on the same families. Prints counts and at most 200 rows."""
import collections, json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from homes import by_hand, draw
from sweep_homes_ms import true_home
from law import by_law

FOLDER, NAMES = sys.argv[1], sys.argv[2].split(",")
R = {n: json.load(open(f"{FOLDER}/{n}.json")) for n in NAMES}; YEARS = list(map(int, R["main"]))
hand = by_hand(); homes = [h for h, _, _ in hand] + draw(); LAW = {}
for y in YEARS:
    LAW[y] = []
    for h in homes:
        t = true_home(h); era = {}
        for m in range(1, 13):
            key = 0 if y not in (2021, 2024) else m >= (4 if y == 2021 else 12)
            if key not in era: era[key] = by_law(t, (y, m))[0]
        LAW[y].append([era[0 if y not in (2021, 2024) else m >= (4 if y == 2021 else 12)] for m in range(1, 13)])
print("##### BY HAND: a month,", " | ".join(NAMES), "| law | by hand")
for i, (h, y, amount) in enumerate(hand):
    print("HAND", h["n"], y, "|", *(R[n][str(y)][i][0] for n in NAMES), "|", LAW[y][i][0], amount, "" if LAW[y][i][0] == amount else "LAW PROGRAM DIFFERS")
def words(h):
    return " ".join(f"{q['id']}:{q['age']}" + (f" ${q['wages']}" if q.get("wages") else "") + (f" other ${q['other']}" if q.get("other") else "") + (" SSI" if q.get("ssi") else "") + (" alien" if q.get("alien") else "")
                    + ("" if q.get("pupil", True) else " no school") + (f" support {q['gets'][0]['amount']}" if q.get("gets") else "") for q in h["people"]) + f"; payee {h['payee']}, head {h['head']}" + ("; care" if h.get("care") else "")
C, big, rows = collections.Counter(), {}, []
for new in NAMES[1:]:
    for old in dict.fromkeys(("main", "before")):
        if new == old: continue
        for y in YEARS:
            for i, h in enumerate(homes[len(hand):], len(hand)):
                a, b, l = R[old][str(y)][i], R[new][str(y)][i], LAW[y][i]; k = (new, "against " + old, y, h["kind"].split(":")[0], h["payee"])
                C[k, "families"] += 1
                if a == b: continue
                d = abs(sum(b) - sum(l)) - abs(sum(a) - sum(l)); way = "nearer" if d < -.01 else "further" if d > .01 else "equal"
                C[k, way] += 1; big[k, way] = max(big.get((k, way), 0), round(abs(d)))
                if way == "nearer" and abs(sum(b) - sum(l)) < .01: C[k, "of them right now"] += 1
                if way == "further" and abs(sum(a) - sum(l)) < .01: C[k, "of them right before"] += 1
                worse = sum(abs(q - r) > abs(p - r) + .01 for p, q, r in zip(a, b, l)); C[k, "families with a month further"] += worse > 0
                if way == "further": rows.append((new, old, y, h["kind"], round(sum(a)), round(sum(b)), round(sum(l)), "months further", worse, h["n"], words(h)))
print("##### COUNTS (yearly grants)")
keys = list(dict.fromkeys(k for k, _ in C))
for k in keys:
    if any(C[k, w] for w in ("nearer", "further", "equal")):
        print(*k, "|", "; ".join(f"{w} {C[k, w]}" + (f" (most ${big[k, w]})" if (k, w) in big else "") for w in ("families", "nearer", "of them right now", "further", "of them right before", "equal", "families with a month further") if C[k, w]))
print("##### TOTALS"); T = collections.Counter()
for (k, w), n in C.items(): T[k[0], k[1], k[2], "stepfamily" if k[3] == "stepfamily" else "mother under 18" if k[3].startswith(("mother", "the same")) else "mixed", w] += n
for k in dict.fromkeys(k[:4] for k in T): print(*k, "|", "; ".join(f"{w} {T[(*k, w)]}" for w in ("families", "nearer", "of them right now", "further", "of them right before", "equal", "families with a month further")))
print("##### LARGEST CHANGE OF THE YEARLY GRANT against main: rise, fall")
for n in NAMES[1:]:
    for g in ("stepfamily", "mother under", "mother of", "the same", "mixed"):
        for y in YEARS:
            ch = [round(sum(R[n][str(y)][i]) - sum(R["main"][str(y)][i])) for i, h in enumerate(homes) if i >= len(hand) and h["kind"].startswith(g)]
            print(n, g, y, max(ch), min(ch), "moved", sum(c != 0 for c in ch))
print("##### TOO HIGH where main was right: the most a year")
for n in NAMES[1:]:
    for y in YEARS:
        up = [(sum(R[n][str(y)][i]) - sum(LAW[y][i]), h["n"], h["kind"]) for i, h in enumerate(homes) if i >= len(hand) and abs(sum(R["main"][str(y)][i]) - sum(LAW[y][i])) < .01]
        print(n, y, max(up), min(up))
print("##### RIGHT: families whose yearly grant is the lawful one")
for y in YEARS:
    for g in ("stepfamily", "mother under", "mother of", "the same", "mixed"):
        mine = [i for i, h in enumerate(homes) if i >= len(hand) and h["kind"].startswith(g)]
        print(y, g, len(mine), *(f"{n}: {sum(abs(sum(R[n][str(y)][i]) - sum(LAW[y][i])) < .01 for i in mine)} right, off by ${round(sum(abs(sum(R[n][str(y)][i]) - sum(LAW[y][i])) for i in mine))}" for n in NAMES), sep=" | ")
print("##### FURTHER:", len(rows), "rows; new, old, year, kind, old amount, new amount, law"); shown = collections.Counter()
for r in sorted(rows, key=lambda r: (r[0] != "now", r[1] != "main", r[2], -abs(r[5] - r[6]) + abs(r[4] - r[6]))):
    shown[r[:2]] += 1
    if shown[r[:2]] <= (70 if r[0] == "now" else 25): print("ROW", *r)
