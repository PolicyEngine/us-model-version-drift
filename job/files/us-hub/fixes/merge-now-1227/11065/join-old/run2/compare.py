"""compare.py <base tree> <head tree> <core>: made-up homes before and after, against the discount calendar worked out here by hand."""
import collections, json, pathlib, subprocess, sys

OLD, TREE, CORE = sys.argv[1:4]
F = pathlib.Path(__file__).resolve().parent
got = []
for tree, name in ((OLD, "base"), (TREE, "head")):
    if subprocess.run([sys.executable, "-I", "-B", str(F / "homes_run.py"), tree, CORE, f"/w/acp-{name}.json"]).returncode:
        print("HOMES", name, "FAILED")
        sys.exit(1)
    got.append(json.load(open(f"/w/acp-{name}.json")))
old, new = got
assert old["homes"] == new["homes"]


def law(home, r):
    """Given who qualifies: EBB May 2021 to February 2022, ACP January 2022 to April 2024, and the partial May 2024."""
    year, tribal, enrolled = home[0], home[6], home[7]
    bill = max(r["broadband_cost_after_lifeline"], 0) / 12
    total = 0
    for month in range(1, 13):
        when = (year, month)
        ebb = min(bill, 75 if tribal else 50) if (2021, 5) <= when <= (2022, 2) and r["is_ebb_eligible"] and (year == 2021 or enrolled) else 0
        cap = 0 if when < (2022, 1) or when > (2024, 5) else (35 if tribal else 14) if when == (2024, 5) else (75 if tribal else 30)
        acp = min(bill, cap) if r["is_acp_eligible"] else 0
        total += max(ebb, acp)
    return total


count, worst, lost, side = collections.Counter(), {}, [], 0
for home, a, b in zip(new["homes"], old["result"], new["result"]):
    before, after, right = a["acp"] + a["ebb"], b["acp"] + b["ebb"], law(home, b)
    key = (home[0], home[1])
    move = "nearer" if abs(after - right) < abs(before - right) - 0.01 else "further" if abs(after - right) > abs(before - right) + 0.01 else "same"
    count[key, move] += 1
    count[key, "right before"] += abs(before - right) < 0.02
    count[key, "right after"] += abs(after - right) < 0.02
    worst[key] = max(worst.get(key, (0,)), (round(abs(after - before), 2), home, round(before, 2), round(after, 2), round(right, 2)), key=lambda x: x[0])
    side = max(side, abs((b["household_net_income"] - a["household_net_income"]) - (after - before)))
    if move == "further" or abs(after - right) >= 0.02:
        lost.append((move, home, a["ebb"], a["acp"], b["ebb"], b["acp"], round(right, 2)))
    if a["is_ebb_eligible"] != b["is_ebb_eligible"] or abs(a["lifeline"] - b["lifeline"]) > 0.005:
        print("OTHER RESULT MOVED", home)
for key in sorted({k for k, _ in count}):
    n = sum(count[key, m] for m in ("nearer", "further", "same"))
    print("YEAR", key[0], key[1], "homes", n, "nearer", count[key, "nearer"], "further", count[key, "further"], "right before", count[key, "right before"], "right after", count[key, "right after"], "| largest move", worst[key])
print("largest difference between the move in net income and the move in both discounts:", round(side, 3))
print("homes that end further or not at the hand amount:", len(lost))
for x in lost[:60]:
    print("  ", *x)
print("bill and income limits, 2022 and 2024 (home, EBB and ACP before, EBB and ACP after):")
for home, a, b in zip(new["homes"], old["result"], new["result"]):
    if home[0] in (2022, 2024) and home[1] != "drawn" and not (home[1] == "bill limit" and home[6]):
        print("  ", home, round(a["ebb"], 2), round(a["acp"], 2), "->", round(b["ebb"], 2), round(b["acp"], 2))
print("HOMES compared")
