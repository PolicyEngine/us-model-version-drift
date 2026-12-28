"""before (main without #11418), now (main with it) and repair, against law.py. Argument: the folder with the three result files."""
import collections, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from homes import YEARS, homes
from law import child_ok, law
R = {v: json.load(open(f"{sys.argv[1]}/{v}.json")) for v in ("before", "now", "repair")}; H = {h["no"]: h for h in homes()}
print(len(H), "homes:", collections.Counter(h["state"] for h in H.values()), "| with an entry from before 2015:", sum(bool(h.get("old")) for h in H.values()))
got = lambda v, n, y: R[v]["amounts"][str(y)].get(str(n))
def far(x, right): return float("inf") if x is None else abs(x - right)
rows = []; tally = collections.defaultdict(collections.Counter)
for n, h in H.items():
    for y in YEARS[h["state"]]:
        a = {v: got(v, n, y) for v in R}; right = law(h, y); k = (h["state"], y)
        for v in R: tally[k][f"stopped {v}"] += a[v] is None
        if right is None or all(x is None for x in a.values()): continue   # no version can work this year out
        for v in R: tally[k][f"at law {v}"] += far(a[v], right) < 0.015
        rows.append((h, y, a, right)); tally[k]["home-years"] += 1
print("\nstate year: home-years with an amount by law | at law before, now, repair | stopped before, now, repair")
for k, c in sorted(tally.items()): print(*k, "|", c["home-years"], "|", *[c[f"at law {v}"] for v in R], "|", *[c[f"stopped {v}"] for v in R])
for old in ("now", "before"):
    near = [(far(a[old], w) - far(a["repair"], w), h, y, a, w) for h, y, a, w in rows if far(a["repair"], w) < far(a[old], w) - 0.005]; worse = [(h, y, a, w) for h, y, a, w in rows if far(a["repair"], w) > far(a[old], w) + 0.005]
    money = [g for g, *_ in near if g != float("inf")]
    print(f"\nrepair against {old}: nearer {len(near)}, of these {len(near) - len(money)} that stopped and {len(money)} by amount, largest {max(money, default=0)}, sum {round(sum(money), 2)}; further {len(worse)}; same {len(rows) - len(near) - len(worse)}", collections.Counter(h["state"] for _, h, *_ in near))
    for h, y, a, w in worse[:60]: print("  FURTHER", y, a, "law", w, h)
off = [(h, y, a, w) for h, y, a, w in rows if far(a["repair"], w) >= 0.015]
print("\nrepair not at the hand amount:", len(off), collections.Counter((h["state"], y) for h, y, *_ in off))
for h, y, a, w in off[:25]: print("  OFF", y, a, "law", w, h)
print("\namounts that moved, by state, now -> repair:", collections.Counter(h["state"] for h, y, a, w in rows if a["now"] != a["repair"]))
print("\nchild-months in Colorado: right / wrong / stopped")
for y in (2012, 2013, 2014, 2015, 2016, 2024):
    line = [str(y)]
    for v in R:
        c = collections.Counter()
        for m, kids in R[v]["children"][str(y)].items():
            for h in H.values():
                if h["state"] != "CO" or h["approved"]: continue
                for k, kid in enumerate(h["kids"]):
                    x = None if kids is None else kids[f"h{h['no']}k{k}"]
                    c["stopped" if x is None else "right" if x == child_ok(kid, y, int(m)) else "wrong"] += 1
        line.append(f"{v} {c['right']} / {c['wrong']} / {c['stopped']}")
    print(" | ".join(line))
for v in R:
    t = [(n, y, x, got(v, n, y)) for y, d in R[v]["twins"].items() for n, x in d.items()]
    apart = [z for z in t if z[2] != z[3]]
    alone = [(n, x, got(v, n, 2026)) for n, x in R[v]["alone"].items() if x != got(v, n, 2026)]
    beside = [(n, x, got(v, n, 2026)) for n, x in R[v]["beside"].items() if x != got(v, n, 2026)]
    print(f"\n{v}: {len(t)} home-years with and without the entries from before 2015, {len(apart)} apart; {len(R[v]['alone'])} homes alone, {len(alone)} apart; {len(R[v]['beside'])} homes in one run with others' entries for 2014, {len(beside)} apart", apart[:3], alone[:3], beside[:3])
    print("  errors:", [(n, e[-190:]) for e, n in sorted(R[v]["errors"].items(), key=lambda z: -z[1])[:6]])
worse_total = sum(1 for h, y, a, w in rows if far(a["repair"], w) > min(far(a["now"], w), far(a["before"], w)) + 0.005)
print("\nfurther than either earlier version:", worse_total); sys.exit(0)
