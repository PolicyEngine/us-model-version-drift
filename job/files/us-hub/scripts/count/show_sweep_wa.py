"""show_sweep_wa.py FOLDER n,n|wrong|further|nearer [month] [how many]: made-up homes with their entries, both grants and the law; moves of $1 or more."""
import random, sys
F, want = sys.argv[1], sys.argv[2]; M = int(sys.argv[3]) if len(sys.argv) > 3 else 1; N = int(sys.argv[4]) if len(sys.argv) > 4 else 10 ** 6; sys.argv = [sys.argv[0], F]
from tally_sweep_wa import *
picked = []
for x in rows:
    a, b, l = x["main"][M - 1], x["repair"][M - 1], x["law"][M - 1]; d, e = abs(a - l), abs(b - l)
    if str(x["n"]) in want.split(",") or abs(a - b) >= .995 and (want == "wrong" and d < CENT <= e or want == "further" and e > d or want == "nearer" and e < d): picked.append(x)
if len(picked) > N: picked = random.Random(1226).sample(picked, N)
for x in picked:
    a, b = x["main"][M - 1], x["repair"][M - 1]; e = x["home"]["entered"]
    print(f"\nHOME {x['n']} {x['kind']} main {a:.2f} repair {b:.0f} law {x['law'][M - 1]} ({x['law_all'][M - 1]}) | {' | '.join(sorted(kinds(x['home'], x['true'], M)))}\n   {({k: v for k, v in e.items() if v not in (False, {})})} returns {x['home']['returns']} {x['home'].get('care') or ''}{'' if x['home']['good_cause'] else ' NO GOOD CAUSE'}\n   law {by_law(x['true'], (2026, M))[1]}")
    for q in x["true"]["people"]:
        print("  ", q["id"], q["age"], "SSI" if q.get("ssi") and (q["ssi"] is True or q["ssi"][M - 1]) else "", {k: v for k, v in q.items() if v not in (0, False, None, [], "") and k not in ("id", "age", "hours", "ssi", "incapacitated")}, "OUT OF SCHOOL" if q.get("pupil") is False else "")
