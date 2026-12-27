"""Compares the amounts of main, the pull request's old commit and the new commit with the lawful amounts. Prints counts and at most 200 losers."""
import json
import pathlib
import sys
from collections import Counter, defaultdict
from fractions import Fraction as Q

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import rules_count as R  # noqa: E402

got = {n: json.loads(pathlib.Path(f"/tmp/count-{n}.json").read_text()) for n in ("main", "base", "head")}
CENTS = 0.02
table, gaps, losers, small = defaultdict(Counter), defaultdict(lambda: [0, 0]), [], Counter()
changed, limit, kept = Counter(), Counter(), Counter()
for number, home in enumerate(R.homes()):
    test, key = home.get("test", "ssi"), str(number)
    amounts = []  # (what, child, law)
    if "amount" in home:
        law = 12 * max(Q(0), 994 - max(Q(0), home["counted"] - 20))
        amounts.append(("SSI", "ssi", "child0", law))
    elif test in ("ssi", "months"):
        kids = [i for i, c in enumerate(home["children"]) if c["disabled"]]
        paid, countable = R.ssi_year(home, home.get("year", 2026))
        for place, i in enumerate(kids):
            amounts.append(("SSI", "ssi", f"child{i}", paid[place]))
            if test == "months":
                amounts.append(("SSI countable income", "ssi_countable_income", f"child{i}", countable[place]))
    elif test == "optional":
        amounts.append(("Medicaid countable income", "medicaid_optional_senior_or_disabled_countable_income", "child0", R.ssi_year(home)[1][0]))
    elif test == "medically needy":
        for i, c in enumerate(home["children"]):
            if c["disabled"]:
                amounts.append(("medically needy income", "medicaid_medically_needy_ssi_countable_income_monthly", f"child{i}", Q(got["main"][key]["medicaid_medically_needy_ssi_countable_income_monthly"][f"child{i}"])))
    elif test == "care":
        own = home["children"][0]["from_absent"] * Q(2, 3)
        ssi = max(Q(0), 994 - max(Q(0), own - 20))
        share = max(Q(0), own + ssi - 994)
        amounts += [("SSI", "ssi", "child0", 12 * ssi), ("Iowa's payment for care", "ia_ssa", "child0", 12 * max(Q(0), home["cost"] - share))]
    elif test == "blind":
        earned = sum(p["wages"] for p in home["parents"])
        pays = home["parents"][1]["pays"]
        amounts.append(("New Hampshire deemed income", "nh_ssp_unearned_income_deemed_from_ineligible_parent", "child0", 12 * max(Q(0), Q(max(0, earned - pays - 85), 2) - 1_491)))
    for what, variable, label, law in amounts:
        main, base, head = (got[n][key][variable][label] for n in ("main", "base", "head"))
        law = float(law)
        off_main, off_head, off_base = abs(main - law), abs(head - law), abs(base - law)
        place = (what, home["kind"])
        right_main, right_head = off_main <= CENTS, off_head <= CENTS
        for off in (off_main, off_head):
            small[place] += CENTS < off <= 0.5
        if right_main and right_head:
            word = "right in both"
        elif right_head:
            word = "right only now"
        elif right_main:
            word = "right only on main"
        else:
            word = "neither, nearer now" if off_head < off_main - CENTS else "neither, further now" if off_head > off_main + CENTS else "neither, the same"
        table[place][word] += 1
        table[place]["people"] += 1
        gaps[place] = [max(gaps[place][0], off_main), max(gaps[place][1], off_head)]
        if abs(head - base) > CENTS:
            changed[(place, "nearer than the old commit" if off_head < off_base - CENTS else "further than the old commit" if off_head > off_base + CENTS else "as near")] += 1
        if off_head > off_main + CENTS:
            losers.append((round(off_head - off_main, 2), what, home["kind"], label, dict(main=round(main, 2), old=round(base, 2), now=round(head, 2), law=round(law, 2)), {k: v for k, v in home.items() if k not in ("kind", "test", "counted")}))
        if what == "Medicaid countable income":
            top = 15_960
            limit[(("right" if (main <= top) == (law <= top) else "wrong") + " on main", ("right" if (head <= top) == (law <= top) else "wrong") + " now")] += 1
WORDS = ["people", "right in both", "right only now", "right only on main", "neither, nearer now", "neither, the same", "neither, further now"]
print("COUNT | what | kind | " + " | ".join(WORDS) + " | largest gap on main | largest gap now | within 50 cents but over 2")
total = defaultdict(Counter)
for place in sorted(table):
    print("COUNT |", " | ".join(place), "|", " | ".join(str(table[place][w]) for w in WORDS), "|", round(gaps[place][0], 2), "|", round(gaps[place][1], 2), "|", small[place])
    total[place[0]].update(table[place])
for what in sorted(total):
    print("TOTAL |", what, "|", " | ".join(str(total[what][w]) for w in WORDS))
print("LIMIT $15,960:", dict(limit))
for k, v in sorted(changed.items()):
    print("CHANGED FROM THE OLD COMMIT |", k, v)
losers.sort(key=lambda row: -row[0])
worst = {}
for row in losers:
    worst.setdefault(row[1:3], (row[0], row[4]))
print("LARGEST EXTRA DISTANCE |", worst)
print("LOSERS", len(losers), "| by kind:", dict(Counter((row[1], row[2]) for row in losers)))
seen = Counter()
for row in losers:
    seen[row[1:3]] += 1
    if seen[row[1:3]] <= 15 and sum(min(v, 15) for v in seen.values()) <= 200:
        print("LOSER |", " | ".join(str(x) for x in row))
