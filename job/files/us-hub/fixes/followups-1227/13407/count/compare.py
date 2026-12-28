"""Today's main, the change, and the law on the same families. Prints counts and at most 200 rows."""
import collections, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from law import by_law
from sets import FIRST_HAND, by_set
from sweep_homes_ms import true_home

R = {n: json.load(open(f"{sys.argv[1]}/{n}.json")) for n in ("main", "now")}; SETS = by_set(); YEARS = list(map(int, R["main"])); HAND = len(FIRST_HAND); near = lambda a, b: abs(a - b) < .01
memo = {}


def law(name, y):
    if (name, y) not in memo:
        memo[name, y] = []
        for h in SETS[name]:
            t = true_home(h); before = lambda m: y == 2021 and m < 4 or y == 2024 and m < 12
            era = {key: by_law(t, (y, m))[0] for key, m in {before(m): m for m in (1, 12)}.items()}
            memo[name, y].append([era[before(m)] for m in range(1, 13)])
    return memo[name, y]


def words(h):
    return " ".join(f"{q['id']}:{q['age']}" + (f" ${q['wages']}" if q.get("wages") else "") + (f" other ${q['other']}" if q.get("other") else "") + (" SSI" if q.get("ssi") else "") + (" alien" if q.get("alien") else "")
                    + ("" if q.get("pupil", True) else " no school") + (f" support {q['gets'][0]['amount']}" if q.get("gets") else "") for q in h["people"]) + f"; payee {h['payee']}, head {h['head']}"


print("##### BY HAND, a month: main | now | law | by hand"); wrong = 0
for i, (h, y, amount) in enumerate(FIRST_HAND):
    l = law("first", y)[i][0]; wrong += l != amount
    print("HAND", h["n"], y, "|", R["main"][str(y)]["first"][i][0], R["now"][str(y)]["first"][i][0], "|", l, amount)
print("the calculation by law differs from the hand amount in", wrong, "of", HAND)
group = lambda k: "stepfamily" if k == "stepfamily" else "grid" if k == "grid" else "mixed" if k.startswith("mixed") else "couple with somebody under 18"
C, D, big, right, rows, change = collections.Counter(), collections.Counter(), {}, collections.Counter(), [], {}
for y in YEARS:
    for name in ("first", "fresh", "grid"):
        if name not in R["main"][str(y)]: continue
        for i, h in enumerate(SETS[name]):
            if name == "first" and i < HAND: continue
            a, b, l = (sum(x) for x in (R["main"][str(y)][name][i], R["now"][str(y)][name][i], law(name, y)[i])); k = (name, y, group(h["kind"]), "payee " + h["payee"])
            C[k, "families"] += 1; right[k, "main"] += near(a, l); right[k, "now"] += near(b, l); D[k, "main"] += abs(a - l); D[k, "now"] += abs(b - l)
            if R["main"][str(y)][name][i] == R["now"][str(y)][name][i]: continue
            change.setdefault((name, y, group(h["kind"])), []).append((round(b - a), h["n"]))
            d = abs(b - l) - abs(a - l); way = "nearer" if d < -.01 else "further" if d > .01 else "equal"; C[k, way] += 1; big[k, way] = max(big.get((k, way), 0), round(abs(d))); D[k, way] += abs(d)
            if way == "further": rows.append((name, y, h["kind"], round(a), round(b), round(l), h["n"], words(h)))
print("##### COUNTS of yearly grants, change against today's main")
for k in dict.fromkeys(k for k, _ in C):
    print(*k, "|", f"{C[k, 'families']} families;", "; ".join(f"{w} {C[k, w]} (most ${big.get((k, w), 0)}, together ${round(D[k, w])})" for w in ("nearer", "further", "equal") if C[k, w]) or "none moves",
          f"; lawful amount: main {right[k, 'main']}, now {right[k, 'now']}; distance from the law together: main ${round(D[k, 'main'])}, now ${round(D[k, 'now'])}")
print("##### TOTALS by set, year and group"); T = collections.Counter()
for (k, w), n in C.items(): T[k[:3], w] += n
for k in dict.fromkeys(k for k, _ in T): print(*k, "|", *(f"{w} {T[k, w]};" for w in ("families", "nearer", "further", "equal")))
print("##### LARGEST RISE AND FALL of the yearly grant")
for k, v in change.items(): print(*k, "| rise", max(v), "| fall", min(v), "| rises", sum(c > 0 for c, _ in v), "falls", sum(c < 0 for c, _ in v))
print("##### WITH EVERYBODY'S MEMBERSHIP ENTERED: the lawful amount in how many")
base = [("first", i) for i, h in enumerate(SETS["first"]) if i >= HAND and h["kind"].startswith(("stepfamily", "mother", "the same"))] + [("fresh", i) for i in range(len(SETS["fresh"]))]
for y in YEARS:
    s, L = R["now"][str(y)]["settled"], law("settled", y); C2 = collections.Counter()
    for j, (name, i) in enumerate(base):
        h = SETS[name][i]; assert h["people"] == SETS["settled"][j]["people"]
        a, b, l = (sum(x) for x in (R["main"][str(y)][name][i], R["now"][str(y)][name][i], L[j])); e = sum(s[j]); g = group(h["kind"])
        C2[g, "families"] += 1; C2[g, "lawful with the entry"] += near(e, l)
        kind = "further" if abs(b - l) > abs(a - l) + .01 else "still off" if not near(b, l) else ""
        if kind:
            C2[g, kind] += 1; C2[g, kind + ", lawful with the entry"] += near(e, l)
            if kind == "further" and not near(e, l): print("NOT SETTLED", y, round(a), round(b), round(l), "with the entry", round(e), words(h))
    print(y, {" ".join(k): n for k, n in C2.items()})
print("##### FURTHER:", len(rows), "rows; set, year, kind, main, now, law"); shown = collections.Counter()
for r in sorted(rows, key=lambda r: (r[0], r[1], r[3] - r[4])):
    shown[r[0]] += 1
    if shown[r[0]] <= (40 if r[0] == "grid" else 60): print("ROW", *r)
print("##### GRID 2026, a month: payee entered, mother on SSI with $650, husband's wages -> main, now, law")
for i, h in enumerate(SETS["grid"]):
    if "$650 on SSI" in h["n"] or "$400, husband" in h["n"] and h["n"].endswith("blank"):
        print("GRID", h["n"], "|", *(f"{y}: {R['main'][str(y)]['grid'][i][0]:.0f} {R['now'][str(y)]['grid'][i][0]:.0f} {law('grid', y)[i][0]}" for y in (2026, 2023)), sep=" | ")
