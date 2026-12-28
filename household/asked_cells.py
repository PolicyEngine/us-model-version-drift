"""asked_cells.py PART KEEP: every value that the plain request asks for, in every year: plain today, plain repaired, full today, full repaired."""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rate_homes

part, keep = sys.argv[1], Path(sys.argv[2])


def read(name):
    f = keep / name
    return {row["home"]: row for row in map(json.loads, f.open())} if f.is_file() else {}


def value(doc, plural, who, name, period):
    if doc is None:
        return "not run"
    if "answer" not in doc:
        return doc["error"][:200]
    cell = doc["answer"]["household"][plural][who].get(name, {}).get(period, "absent")
    return [round(x, 5) if isinstance(x, float) else x for x in cell] if isinstance(cell, list) else cell


for name, code, home, policy, asks in rate_homes.cases(part):
    request = rate_homes.asking(home, asks); print(f"\n=== {name}")
    for service in ("api", "sim"):
        old, new = (read(f"{service}-{side}.jsonl").get(name) for side in ("before", "after"))
        if not old and not new:
            continue
        for plural, group in request.items():
            if not isinstance(group, dict):
                continue
            for who, one in group.items():
                for variable, cells in one.items():
                    if not isinstance(cells, dict):
                        continue
                    for period, sent in cells.items():
                        if sent is None:
                            four = [value(doc and doc.get(which), plural, who, variable, period) for which in ("plain", "full") for doc in (old, new)]
                            flags = [text for text, wrong in (("plain moved", four[0] != four[1]), ("PLAIN REPAIRED IS NOT FULL TODAY", four[1] != four[2]), ("FULL MOVED", four[2] != four[3]), ("PLAIN AND FULL REPAIRED DIFFER", four[1] != four[3])) if wrong]
                            print(" | ".join(map(str, (service, who, variable, period, *four, ", ".join(flags)))))
