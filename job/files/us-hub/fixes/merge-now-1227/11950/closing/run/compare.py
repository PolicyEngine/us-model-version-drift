"""compare.py <drawn students> <main> <before the repairs> <now>: nearer and further from the law, with the largest amounts, the kinds and at most 200 of the homes that end further."""
import collections, json, sys
from rule import award, filing_status, other_families

homes = json.load(open(sys.argv[1]))
main, joined, now = (json.load(open(p)) for p in sys.argv[2:5])
off = [h["number"] for h in homes if abs(now[str(h["number"])]["agi"] - h["wage"]) > .01 or abs(now[str(h["number"])]["fpg"] - h["guideline"]) > .01]
print("homes whose income or guideline in the model isn't the drawn one:", len(off), off[:5])
moved = [n for n in main if len({r[n]["pell_grant_head_contribution"] for r in (main, joined, now)}) > 1]
print("homes whose index before the cap differs between the three versions:", len(moved))
print("kinds drawn:", dict(collections.Counter(h["kind"] for h in homes)))
print("parent IDs:", dict(collections.Counter(h["record"] for h in homes)), "| own-child count entered:", sum(1 for h in homes if h["count"]))


def compare(title, before, after, twins):
    rows = []
    for h in homes:
        n = str(h["number"])
        index = h["index"] if h["index"] is not None else after[n]["pell_grant_head_contribution"]
        others = other_families(h)
        if twins and not others:
            continue
        law = award(h, index, others if twins else None)
        b, a = before[n]["pell_grant"], after[n]["pell_grant"]
        rows.append((abs(b - law) - abs(a - law), h, b, a, law, bool(others)))
    near, far = [r for r in rows if r[0] > .5], [r for r in rows if r[0] < -.5]
    right = lambda k: sum(1 for r in rows if abs(r[k] - r[4]) < .5)
    print(f"\n== {title}: {len(rows)} students. Nearer {len(near)} (largest {max((r[0] for r in near), default=0):,.0f}, sum {sum(r[0] for r in near):,.0f}), "
          f"further {len(far)} (largest {-min((r[0] for r in far), default=0):,.0f}, sum {-sum(r[0] for r in far):,.0f}). Exactly the law's amount: before {right(2)}, after {right(3)}")
    if not twins:
        print("   of these, entries that fit one family only: nearer", sum(1 for r in near if not r[5]), "further", sum(1 for r in far if not r[5]))
    label = lambda r: (r[1]["kind"], r[1]["record"], "+".join(sorted({p["relation"] for p in r[1]["people"] if p["role"] == "dependent"})), "count" if r[1]["count"] else "no count", "status entered" if r[1]["status_entered"] else "status open",
                       "fits two families" if r[5] else "fits one")
    for name, some in (("nearer", near), ("further", far), ("wrong after, not moved", [r for r in rows if abs(r[0]) <= .5 and abs(r[3] - r[4]) > .5])):
        for k, c in collections.Counter(map(label, some)).most_common(40):
            r = next(r for r in some if label(r) == k)
            print(f"   {name} {c}: {' | '.join(k)} | e.g. no. {r[1]['number']}, wage {r[1]['wage']:,}, size {r[1]['size']}: {r[2]:,.0f} -> {r[3]:,.0f}, law {r[4]:,}")
    return far


compare("main -> now", main, now, False)
far = compare("change without the repairs -> now", joined, now, False)
compare("main -> change without the repairs", main, joined, False)
compare("TWINS (same entries, the other family), main -> now", main, now, True)
compare("TWINS (same entries, the other family), change without the repairs -> now", joined, now, True)
status = [h for h in homes if not h["status_entered"] and now[str(h["number"])]["status"].split(".")[-1] != filing_status(h)]
print("\nmodel's filing status isn't the law's:", len(status), dict(collections.Counter(h["kind"] for h in status)))
print("\nhomes that end further, main -> now (at most 200):")
for h in homes:
    n = str(h["number"]); index = h["index"] if h["index"] is not None else now[n]["pell_grant_head_contribution"]; law = award(h, index); b, a = main[n]["pell_grant"], now[n]["pell_grant"]
    if abs(a - law) - abs(b - law) > .5:
        print(" ", n, h["kind"], h["record"], [(p["relation"], p["age"], p["parents"], p["unit"], p["home"]) for p in h["people"]], "count", h["count"], "wage", h["wage"], "index", h["index"], f"{b:,.0f} -> {a:,.0f}, law {law:,}")
