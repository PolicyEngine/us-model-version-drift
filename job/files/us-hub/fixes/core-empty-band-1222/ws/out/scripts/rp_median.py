"""Medians of rp_speed.py's lines, and the change against main."""
import collections, re, statistics, sys
got = collections.defaultdict(list)
for line in open(sys.argv[1]):
    if not line.startswith("SPEED"): continue
    head, rest = line[6:].split(": ", 1); tree, version, *off = head.split()
    for name, number in re.findall(r"([a-z+\-]+|300 loads) (\d+\.\d+)", rest): got[(tree + " " + " ".join(off)).strip(), name, version].append(float(number))
for (tree, name, version), numbers in got.items():
    if version != "main": continue
    new = got[tree, name, "change"]; a, b = statistics.median(numbers), statistics.median(new)
    print(f"{tree} {name}: main median {a:.3f} ({min(numbers):.3f}-{max(numbers):.3f}, n={len(numbers)}), change {b:.3f} ({min(new):.3f}-{max(new):.3f}, n={len(new)}), {100 * (b / a - 1):+.1f}%")
