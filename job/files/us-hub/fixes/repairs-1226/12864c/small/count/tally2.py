"""Homes that keep main's amount although every reading of the entries gives one other award: how many, and the largest difference. And the rows of the description that were not run yet."""
import collections, json, sys
src = open(__file__.replace("tally2.py", "tally.py")).read().split("rows = []; T = C()")[0]
W = sys.argv[1]; open(W + "/old.json", "a").close(); json.dump(json.load(open(W + "/new.json")), open(W + "/old.json", "w")); exec(src)
Z = collections.defaultdict(list); K = C()
for n, c in CS.items():
    if n.startswith("row "): print(n[4:], "main", M[n], "now", N[n]); continue
    y, H = k.parse(c)
    for h in H:
        kd = kind(y, h, "new")
        if not kd: continue
        ix = [u["ix"] for u in h["units"]]; m, w = sum(M[n][i] for i in ix), sum(N[n][i] for i in ix); K[kd] += 1; R = k.readings(y, h); v = {x[1] for x in R.values()} if R else {None}
        if len(v) == 1 and None not in v and w not in v: Z[kd].append((abs(w - min(v)), w, min(v), y, line(h)))
print(sum(K.values()), dict(K))
for kd, L in Z.items(): L.sort(reverse=True); print(kd, len(L), "kept too much", sum(a[1] > a[2] for a in L), "too little", sum(a[1] < a[2] for a in L)); [print("   ", *a) for a in L[:3]]
