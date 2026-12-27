"""Prints the hand table and compares the made-up homes of main, the old commit and the new commit."""
import json
import os
import pathlib
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.environ["PROBEDIR"])
import hand  # noqa: E402
import made  # noqa: E402

names = [n for n in ("main", "base", "head", "joined") if pathlib.Path(f"/tmp/amounts-{n}.json").exists()]
got = {n: json.loads(pathlib.Path(f"/tmp/amounts-{n}.json").read_text()) for n in names}
print("HAND | household | amount of | by law |", " | ".join(names))
for i, h in enumerate(hand.HAND):
    for variable, label, law in h["reads"]:
        row = [got[n][f"hand{h['year']}"][variable][str(i)][label] for n in names]
        print("HAND |", h["name"], "|", variable, label, "|", law, "|", " | ".join(f"{v:.2f}" for v in row), "" if abs(row[-1] - law) <= .02 else "| <> LAW")
if "head" in names and "law" in got["head"]:
    table, worst, losers = defaultdict(Counter), defaultdict(float), []
    moved = Counter()
    for i, h in enumerate(made.homes()):
        key = str(i)
        if not h["kind"].startswith("same"):
            kids = [f"k{j}" for j, c in enumerate(h["children"]) if c["disabled"]]
            for label, law in zip(kids, made.lawful(h)):
                a, b = (abs(got[n]["law"]["ssi"][key][label] - law) for n in ("main", "head"))
                word = "right in both" if max(a, b) <= .02 else "only now" if b <= .02 else "only main" if a <= .02 else "neither, nearer" if b < a - .02 else "neither, further" if b > a + .02 else "neither, same"
                table[h["kind"]][word] += 1
                worst[h["kind"]] = max(worst[h["kind"]], b)
                if word in ("only main", "neither, further") or (b > .02 and h["kind"] in ("SSI", "student: absent parent pays, id entered")):
                    losers.append((round(b, 2), h["kind"], round(law, 2), [round(got[n]["ssi" and "law"]["ssi"][key][label], 2) for n in names], h))
        else:
            kind = "209b" if "209" in h["kind"] else "same"
            for variable, values in got["main"][kind].items():
                for label, v in values[key].items():
                    moved[(h["kind"], variable, "moved" if abs(v - got["head"][kind][variable][key][label]) > .02 else "same")] += 1
                    if abs(v - got["head"][kind][variable][key][label]) > .02:
                        losers.append((round(abs(v - got["head"][kind][variable][key][label]), 2), h["kind"], variable, label, h))
    for k in sorted(table):
        print("COUNT |", k, "|", sum(table[k].values()), "|", dict(table[k]), "| largest gap now", round(worst[k], 2))
    for k, v in sorted(moved.items()):
        print("SAME? |", *k, "|", v)
    print("ROWS TO LOOK AT", len(losers))
    for row in sorted(losers, key=lambda x: -x[0])[:25]:
        print("ROW |", str(row)[:700])
