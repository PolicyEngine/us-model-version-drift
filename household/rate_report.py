"""rate_report.py PART KEEP OUT: every difference between the old and the new full answers by kind, and the plain requests row by row."""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare, rate_homes

part, keep, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
Y = rate_homes.YEAR


def read(name):
    f = keep / name
    return {row["home"]: row for row in map(json.loads, f.open())} if f.is_file() else {}


sides = {(service, side): read(f"{service}-{side}.jsonl") for service in ("api", "sim") for side in ("before", "after")}
plain_inputs = {code: set(json.loads((keep / f"inputs-{code}.json").read_text())) for code in ("us", "uk") if (keep / f"inputs-{code}.json").is_file()}
rows = []
for name, code, home, policy, asks in rate_homes.cases(part):
    print(f"\n=== {name}")
    for side in ("before", "after"):
        info = sides["api", side].get(name, {}).get("list")
        if info:
            print(f"{side}: listed {len(info['listed'])}: {info['listed']} | held but not listed: {info['held but not listed']} | branches after construction: {info['branches after construction']} | {info.get('seconds', 0):.3f} s")
    for service in ("api", "sim"):
        old, new = (sides[service, side].get(name) for side in ("before", "after"))
        if not old or not new:
            print(service, "NOT CALCULATED", bool(old), bool(new)); continue
        for which in ("plain", "full"):
            print(f"{service} {which}: {old[which]['seconds']:.1f} s before, {new[which]['seconds']:.1f} s after", old[which].get("error", ""), new[which].get("error", ""))
        if "error" in old["full"] or "error" in new["full"]:
            continue
        moves = list(compare.differences(old["full"]["answer"], new["full"]["answer"]))
        entered = {key for group in home.values() if isinstance(group, dict) for one in group.values() for key in one}
        blank, other = {}, []
        for kind, path, left, right in moves:
            variable = path[3] if path[0] == "household" and len(path) > 4 else None
            if variable in plain_inputs[code] and variable not in entered:
                blank.setdefault(variable, []).append((path[2], kind, compare.describe(left).get("value"), compare.describe(right).get("value")))
            else:
                other.append([kind, list(map(str, path)), compare.describe(left), compare.describe(right)])
        cells = sum(len(one) for group in new["full"]["answer"]["household"].values() if isinstance(group, dict) for one in group.values())
        print(f"{service} full answers: {cells} cells, {len(moves)} differences: {sum(map(len, blank.values()))} in blank inputs, {len(other)} elsewhere")
        for variable, found in blank.items():
            print("   blank input", variable, found[:8])
        for one in other[:200]:
            print("   ELSEWHERE", one)
        for plural, names in asks.items():
            for who in home[plural]:
                for variable in names:
                    if variable in entered and variable in home[plural][who]:
                        continue
                    cell = [doc["answer"]["household"][plural][who][variable][Y] if "answer" in doc else doc["error"][:80] for doc in (old["plain"], new["plain"], old["full"], new["full"])]
                    rows.append({"home": name, "service": service, "who": who, "variable": variable, "plain_today": cell[0], "plain_repaired": cell[1], "full_today": cell[2], "full_repaired": cell[3]})
print("\nservice | home | who | variable | plain today | plain repaired | full today | full repaired")
for row in rows:
    flags = [] if row["plain_repaired"] == row["full_today"] else ["REPAIRED DIFFERS FROM FULL"]
    flags += [] if row["full_today"] == row["full_repaired"] else ["FULL MOVED"]
    flags += ["corrected"] if row["plain_today"] != row["plain_repaired"] else []
    print(" | ".join(map(str, (row["service"], row["home"], row["who"], row["variable"], row["plain_today"], row["plain_repaired"], row["full_today"], row["full_repaired"], ", ".join(flags)))))
(out / f"rows-{part}.json").write_text(json.dumps(rows))
