"""show_file_wa.py FOLDER way|unit,unit [month] [-own] [n]: units of the file with their entries, both grants and the law. way: further, wrong (right on main, wrong now), nearer; only moves of $1 or more."""
import random, sys
F, want, M = sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 1; own = [x for x in sys.argv if x == "-own"]; N = int(sys.argv[-1]) if len(sys.argv) > 4 and sys.argv[-1].isdigit() else 10 ** 6; sys.argv = [sys.argv[0], F, *own]
from tally_file_wa import *
ids = sorted(set(units["main"]) | set(units["repair"]), key=int); picked = []
for u in ids:
    m, r = grant("main", u, M), grant("repair", u, M)
    if u not in want.split(",") and abs(m - r) < 1: continue
    k, l, notes = kinds(u, M); l = sum(n[4] for n in notes if n[3] == "TANF"); a, b = abs(m - l), abs(r - l); is_ = {"nearer" if b < a else "further" if b > a else "as far"} | ({"wrong"} if a < .995 <= b else set())
    if u in want.split(",") or want in is_: picked.append((u, m, r, l, notes, k))
if len(picked) > N: picked = random.Random(1226).sample(picked, N)
for u, m, r, l, notes, k in picked:
    h = home(u, M); raw = {x["person_id"]: x for x in people[u]}; print(f"\nUNIT {u} weight {weight(u):.0f} main {m:.2f} repair {r:.0f} law {l} | cash {row(u)['spm_unit_cash_assets']} vehicles {h['vehicles']} care {h.get('care', '')} | {' | '.join(sorted(k))}\n   law: {notes}")
    for q in h["people"]:
        keep = {a: round(b, 2) if isinstance(b, float) else b for a, b in q.items() if b not in (0, False, None, [], "") and a not in ("id", "age", "tax", "filer", "hours", "sex", "pupil", "support", "rrp", "listed", "dependent", "incapacitated")}
        x = raw[q["id"]]; print("  ", q["id"], q["age"], q["sex"], "tax" + q["tax"], "filer" if q["filer"] else "dep", f"rrp {q['rrp']}", "parent" if q["listed"] else "", keep)
