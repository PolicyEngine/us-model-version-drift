"""Compares the model before and now with the law. Prints counts, amounts, the homes that end further, twins, and the checks of the website's defaults and of homes alone."""
import collections, json

import ca_law as W


def model(r, key):
    if r[key + "|is_medicaid_eligible"]:
        return "Medi-Cal"
    if r[key + "|is_chip_fcep_eligible_person"]:
        return "Access Program"
    if r[key + "|ca_cchip_eligible"]:
        return "County program"
    return "none"


def describe(h):
    return " ".join(f"{n}:{c['age']}{'p' if c['pregnant'] else ''}{'s' if c['student'] else ''} ${c['wages']:,}" + (f"+{c['interest']}" if c["interest"] else "") + (f"<{','.join(c['parents'])}" if c["parents"] else "") + (f"={c['spouse']}" if c["spouse"] else "") for n, c in h["people"].items())


def show(homes, res):
    bad, before, now, other = [], res["before"], res["now"], res["condition"]
    print("\n===== chosen homes (medi/access/county by person; chip and credit in dollars a year)")
    for h in homes:
        if h["group"] != "chosen":
            continue
        law = W.Law(h)
        for style in ("ids", "plain"):
            tag = f"h{h['id']}_{style}_"
            units = [f"{tag}{i}" for i in range(len(h["returns"]) + len(h["outside"]))]
            line = lambda r: ", ".join(model(r, tag + n) for n in h["people"]) + f" | medicaid {sum(r[tag + n + '|medicaid'] for n in h['people']):,.2f} chip {sum(r[tag + n + '|chip'] for n in h['people']):,.2f} credit {sum(r[u + '|aca_ptc'] for u in units):,.2f}"
            print(f"{h['year']} {h['name']} [{style}] size {[int(now[tag + n + '|chip_household_size']) for n in h['people']]}\n   before {line(before)}\n   now    {line(now)}\n   law    {', '.join(law.result(n) for n in h['people'])}")
    print("\n===== random homes")
    for group in ("spread", "near"):
        for year in (2025, 2026):
            for style in ("ids", "plain"):
                count, amounts, rows, cond, wrong = collections.Counter(), collections.Counter(), [], collections.Counter(), collections.Counter()
                biggest = collections.defaultdict(lambda: (0, ""))
                seen = 0
                for h in homes:
                    if h["group"] != group or h["year"] != year:
                        continue
                    seen += 1
                    law, tag = W.Law(h), f"h{h['id']}_{style}_"
                    units = [f"{tag}{i}" for i in range(len(h["returns"]) + len(h["outside"]))]
                    moved, ends = False, set()
                    for n in h["people"]:
                        k, right = tag + n, law.result(n)
                        b, a, o = model(before, k), model(now, k), model(other, k)
                        what = "same, right" if a == b == right else "same, wrong" if a == b else "NEARER" if a == right else "FURTHER" if b == right else "changed, wrong both"
                        count[what] += 1
                        if a != b:
                            moved = True
                            ends.add(what)
                            count[f"   {what}: {b} -> {a}"] += 1
                            dollars = now[k + "|chip"] - before[k + "|chip"]
                            amounts[what] += dollars
                            if abs(dollars) > abs(biggest[what][0]):
                                biggest[what] = (dollars, describe(h))
                        if a == b != right:
                            wrong[(h["kind"], f"model {a}, law {right}")] += 1
                        if what == "FURTHER":
                            rows.append(f"   {h['year']} {style} {h['kind']}: {n} {b} -> {a}, law {right} (size {law.size(n)}, income {law.income(n):,.2f}; model {int(now[k + '|chip_household_size'])}, {now[k + '|medicaid_household_income']:,.2f}) {describe(h)}")
                        if o != a:
                            cond["the condition gives the lawful result, the change doesn't" if o == right else "the change gives the lawful result, the condition doesn't" if a == right else "neither"] += 1
                            cond[f"   {h['kind']}: now {a}, with the condition {o}, law {right}"] += 1
                    credit = sum(now[u + "|aca_ptc"] - before[u + "|aca_ptc"] for u in units)
                    if abs(credit) > 0.005:
                        amounts["premium tax credit"] += credit
                        count["homes whose credit moves"] += 1
                        if abs(credit) > abs(biggest["premium tax credit"][0]):
                            biggest["premium tax credit"] = (credit, describe(h))
                    if moved:
                        count["homes that move"] += 1
                        count["homes: " + "/".join(sorted(ends))] += 1
                print(f"\n--- {group}, {year}, entered with {style}: {seen} homes")
                for k, v in sorted(count.items(), key=lambda kv: (kv[0].startswith("   "), kv[0])):
                    print(f"{v:7d}  {k}")
                for k, v in amounts.items():
                    print(f"  sum {k}: {v:,.2f}; largest {biggest[k][0]:,.2f} in {biggest[k][1]}")
                print("  still wrong, same before and now:", "; ".join(f"{k[0]}, {k[1]}: {v}" for k, v in wrong.most_common(12)) or "none")
                print("  the earlier condition beside the change:", "; ".join(f"{k.strip()}: {v}" for k, v in cond.most_common(14)) or "no difference")
                print("\n".join(rows[:50]) or "  nobody ends further")
    print("\n===== twins: the same entries (plain), two different families")
    for h, t in ((h, t) for h in homes for t in homes if h["group"] == t["group"] == "chosen" and h["id"] < t["id"] and "same entries" in t["name"] and t["id"] == h["id"] + 1):
        print(h["name"], "|", t["name"], "| law", W.Law(h).result("c0"), "and", W.Law(t).result("c0"), "| model, plain, both", model(now, f"h{h['id']}_plain_c0"), model(now, f"h{t['id']}_plain_c0"))
    for name in ("defaults", "alone"):
        r = res[name]
        off = [(k, now[k], v) for k, v in r.items() if abs(now[k] - v) > 0.01]
        by = collections.Counter(k.split("|")[1] + " " + k.split("_")[1] for k, *_ in off)
        print(f"\n===== {name}: {len(r)} results, {len(off)} differ from the plain run", dict(by), off[:8])
        if off and name == "defaults":
            bad.append("defaults")
    return bad
