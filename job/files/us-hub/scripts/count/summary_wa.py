"""summary_wa.py FOLDER: the first table of the report, from the tallies in FOLDER/file and FOLDER/sweep. Only moves of $1 or more; the cents that fall away are counted beside it."""
import json, pathlib, sys
D = pathlib.Path(sys.argv[1]); print("| | Month | Move by $1 or more | Nearer | Exactly right now | Further | Right on main, wrong now | Of these over $1,000 a year | Only cents fall away |\n|---|---|---:|---:|---:|---:|---:|---:|---:|")
f = lambda x: f"{x[0]:,} ({x[1]:,})"
for name, tail in (("Washington's own units in the file", "-own"), ("Every state's units under Washington's rules", "")):
    t = json.load(open(D / f"file/tally{tail}.json"))
    for m, word in ((1, "January"), (11, "November")):
        a, b = t[f"month {m}"]["law"]["all"], t[f"month {m}"]["law"]["a_dollar_or_more"]
        print("|", " | ".join([name, word, *(f(b[k]) for k in ("moved", "nearer", "now_right", "further", "was_right", "was_right_over_1000")), f([a["moved"][0] - b["moved"][0], a["moved"][1] - b["moved"][1]])]), "|")
t = json.load(open(D / "sweep/tally.json"))
for k in ("January", "November", "year"):
    a, b = t[k]["all"], t[k]["a_dollar_or_more"]; print("|", " | ".join([f"Sweep, {t['homes']:,} families", k, *(f"{b[x]:,}" for x in ("moved", "nearer", "now_right", "further", "right_to_wrong", "right_to_wrong_over_1000")), f"{a['moved'] - b['moved']:,}"]), "|")
print("\nways, all 12,000:", {k: t[k]["ways"] for k in ("January", "November", "year")}); print("dollars moved in a year by way:", t["year"]["dollars_moved"]); print("distance from the law in a year, main and now:", t["year"]["error_main"], t["year"]["error_repair"])
print("other readings, sweep (all moves of $1 or more: nearer, further):", {k: (v["nearer"], v["further"]) for k, v in t.items() if ", " in k})
