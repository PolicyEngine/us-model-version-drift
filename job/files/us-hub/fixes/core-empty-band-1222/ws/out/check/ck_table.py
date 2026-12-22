import collections, statistics, sys
got = collections.defaultdict(list)
for line in open(sys.argv[1]):
    if line.startswith("TIME "): _, v, a, n, b, m = line.split(); got[v].append((float(a), int(n), float(b), int(m)))
base = {k: statistics.median(r[k] for r in got["main"]) for k in (0, 2)}
for v, rs in got.items():
    m = {k: statistics.median(r[k] for r in rs) for k in (0, 2)}
    print(v, f"n={len(rs)} load {m[0]:.3f} s ({m[0] / base[0] - 1:+.1%}), {min(r[0] for r in rs):.3f}-{max(r[0] for r in rs):.3f}, full collections {sorted({r[1] for r in rs})}; with uprating {m[2]:.3f} s ({m[2] / base[2] - 1:+.1%}) {sorted({r[3] for r in rs})}")
