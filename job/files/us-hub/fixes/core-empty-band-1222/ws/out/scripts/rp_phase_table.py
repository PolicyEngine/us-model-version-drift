"""Sum up rp_phase.py's lines."""
import collections, statistics, sys
got = collections.defaultdict(list)
for line in open(sys.argv[1]):
    if line.startswith("PHASE"):
        _, version, what, _, total, _, collecting, _, full = line.split(); got[what, version].append((float(total), float(collecting), int(full)))
loads = collections.defaultdict(list)
for (what, version), rows in got.items():
    if what == "system":
        print(f"US system build, {version}: median {statistics.median(r[0] for r in rows):.3f} s, range {min(r[0] for r in rows):.3f}-{max(r[0] for r in rows):.3f}, n={len(rows)}, collecting {statistics.median(r[1] for r in rows):.3f} s, full collections {sorted({r[2] for r in rows})}")
    else: loads[version] += [(int(what), *r) for r in rows]
for version, rows in loads.items():
    print(f"US load over {len(rows)} counts of spare objects, {version}: mean {statistics.mean(r[1] for r in rows):.3f} s, range {min(r[1] for r in rows):.3f}-{max(r[1] for r in rows):.3f}; without collecting, mean {statistics.mean(r[1] - r[2] for r in rows):.3f} s")
