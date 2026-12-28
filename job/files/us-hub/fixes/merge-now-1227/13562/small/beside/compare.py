"""Each home alone in the run and with an unrelated home before it: compare.py <folder> <this folder>."""
import json, pathlib, sys
F, bad = pathlib.Path(sys.argv[1]), 0
for label in ("main", "earlier", "new"):
    r = json.loads((F / f"count-{label}.json").read_text())
    for k in r:
        if k + " beside" not in r: continue
        n = off = 0
        for name, v in r[k].items():
            w = r[k + " beside"][name]
            if isinstance(v, str) or isinstance(w, str): print("STOP", label, k, name, v if isinstance(v, str) else w); bad += 1; continue
            assert len(v) == len(w), (k, name, len(v), len(w))
            n += len(v); off += sum(abs(a - b) > 0.011 for a, b in zip(v, w))
        paid = sum(x > 0 for x in r[k]["ar_cdcc"])
        print(f"{label} | {k} | {len(v)} homes, {paid} with a credit | amounts compared {n} | different beside another home {off}")
        bad += bool(off)
print(f"SUMMARY: second household, {bad} problems")
