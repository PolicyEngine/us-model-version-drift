"""probe_compare.py <folder with probe-main.json, probe-before.json, probe-prior.json, probe-now.json>"""
import collections, json, sys
N = ("main", "before", "prior", "now"); R = {n: json.load(open(f"{sys.argv[1]}/probe-{n}.json")) for n in N}
assert len({len(v) for v in R.values()}) == 1 and all(len({(r[n][0], r[n][1], r[n][5]) for n in N}) == 1 for r in ({n: R[n][i] for n in N} for i in range(len(R["now"])))), "other rows"
short = {}
for i, now in enumerate(R["now"]):
    g = now[0]; key = (g if not g.startswith("entry by") else "entries of the time limit", now[5]); s = short.setdefault(key, collections.Counter())
    if now[1] == "STOP": s["STOP"] += 1; continue
    if now[3] is None: s["no hand amount"] += 1; continue
    s["homes"] += 1
    for n in N: s[f"right {n}"] += R[n][i][3] is not None and abs(R[n][i][2] - now[3]) <= 1
    d = abs(R["main"][i][2] - now[3]) - abs(now[2] - now[3]); s["nearer than main"] += d > 1; s["further than main"] += d < -1
    d = abs(R["prior"][i][2] - now[3]) - abs(now[2] - now[3]); s["nearer than the commit before"] += d > 1; s["further than the commit before"] += d < -1
print("\n## Limits and entries, counted (right = within $1 of the hand amount)")
for k, s in short.items(): print(*k, "|", ", ".join(f"{a} {b}" for a, b in s.items()))
print("\n## Limits, one by one: main | c82898e59f | the commit before | now | by hand | cash grant")
for i, now in enumerate(R["now"]):
    if now[0].startswith(("limits", "the child", "grant entered", "membership")): print(now[0], now[5], "|", now[1], "|", *(R[n][i][2] for n in N), "|", now[3], "| grant", now[4], *now[6:], "" if now[3] is None or abs(now[2] - now[3]) <= 1 else "<<< NOT THE HAND AMOUNT")
print("\n## Entries of the time limit, one by one: SNAP main | c82898e59f | the commit before | now | by hand | in January and in February, now")
for i, now in enumerate(R["now"]):
    if now[0].startswith("entry by"): print(now[5], "|", now[0], "|", now[1], "|", *(R[n][i][2] for n in N), "|", now[3], "|", *now[6:], "" if abs(now[2] - now[3]) <= 1 else "<<< NOT THE HAND AMOUNT")
bad = [(R["main"][i][2], R["prior"][i][2], *now[:5], now[5]) for i, now in enumerate(R["now"]) if now[0].startswith("drawn") and now[3] is not None and abs(now[2] - now[3]) > 1]
print("\n## Drawn entries not at the hand amount now:", len(bad)); [print(*b, sep=" | ") for b in bad[:25]]
