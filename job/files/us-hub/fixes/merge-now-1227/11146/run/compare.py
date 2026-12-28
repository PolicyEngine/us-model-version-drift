"""compare.py <before file> <after file>: how far each version is from the hand amounts."""
import csv, gzip, io, json, pathlib, sys
from collections import defaultdict
from homes import groups
from hand import lawful

main, change = (json.load(open(p)) for p in sys.argv[1:3])
target, main, change = change["target"], main["values"], change["values"]
LINE = "state_and_local_sales_or_income_tax"
table, further, wrong, itemizers, taxes = defaultdict(lambda: defaultdict(float)), [], [], 0, []
rows, skipped, compared = [], 0, 0
for name, homes, years, _ in groups():
    for year in years:
        m, c = main[f"{name}|{year}"], change[f"{name}|{year}"]
        for i, h in enumerate(homes):
            if c["filing_status"][i].split(".")[-1] != h["status"]:
                skipped += 1
                continue
            fact = lambda x: {"agi": x["adjusted_gross_income"][i], "medical": x["itemized_medical_expenses"][i], "state_tax": x["state_withheld_income_tax"][i],
                              "local_tax": x["local_income_tax"][i], "sales_tax": x["state_and_local_sales_tax"][i], "standard": x["standard_deduction"][i],
                              "itemizes": x["tax_unit_itemizes"][i] > 0}
            line, amount = lawful(h, year, fact(c))
            itemizers += c["tax_unit_itemizes"][i] > 0
            for kind, column, law in (("line 5a", LINE, line), (h["state"], target.get(h["state"]), amount)):
                if law is None or column not in c:
                    continue
                before, now = m[column][i], c[column][i]
                entry = "new entry used" if h["elect"] or h["add"] or h["sub"] else "no new entry"
                compared += 1
                rows.append([name[:12], year, h["id"], h["state"] if kind != "line 5a" else "5a", round(before, 2), round(now, 2), round(law, 2), int(fact(c)["itemizes"]),
                             round(fact(c)["agi"]), round(fact(c)["medical"], 1), round(fact(c)["state_tax"], 1), round(fact(c)["local_tax"], 1), round(fact(c)["sales_tax"], 1), round(fact(c)["standard"]),
                             round(m["state_income_tax"][i], 2), round(c["state_income_tax"][i], 2)])
                row = table[(name, kind, "2017-22" if year < 2024 else "2024-26", entry)]
                row["home-years"] += 1
                e0, e1 = abs(before - law), abs(now - law)
                row["right on main"] += e0 <= 1
                row["right now"] += e1 <= 1
                record = {"run": name, "year": year, "what": kind, "main": round(before, 2), "now": round(now, 2), "law": round(law, 2), "home": {k: v for k, v in h.items() if v not in (0, "")},
                          "facts": {k: round(v, 2) if not isinstance(v, bool) else v for k, v in fact(c).items()},
                          "state tax": [round(m["state_income_tax"][i], 2), round(c["state_income_tax"][i], 2)]}
                if abs(now - before) > 1:
                    row["moved"] += 1
                    if e1 < e0 - 0.01:
                        row["nearer"] += 1; row["nearer $"] += e0 - e1; row["nearer max $"] = max(row["nearer max $"], e0 - e1)
                    elif e1 > e0 + 0.01:
                        row["further"] += 1; row["further $"] += e1 - e0; row["further max $"] = max(row["further max $"], e1 - e0)
                        further.append(record)
                    else:
                        row["same distance"] += 1
                if e1 > 1:
                    wrong.append(record)
            delta = c["state_income_tax"][i] - m["state_income_tax"][i]
            fed = c["income_tax"][i] - m["income_tax"][i]
            net = c["household_net_income"][i] - m["household_net_income"][i]
            taxes.append((h["state"], year, delta, fed, net, bool(h["elect"]), bool(h["add"] or h["sub"])))
print("home-years that itemize federally with the change:", int(itemizers), "| compared amounts", compared, "| home-years skipped for another filing status", skipped)
back = pathlib.Path("/w/us-hub/fixes/evening-1225/11496/ws/out")
text = io.StringIO(); csv.writer(text).writerows(rows)
packed = gzip.compress(text.getvalue().encode(), 9)
if back.exists() and len(packed) < 1_900_000:
    (back / "b11146-rows.csv.gz").write_bytes(packed)
print("rows file", len(rows), "rows,", len(packed), "bytes")
for key in sorted(table):
    print("|", " | ".join(map(str, key)), "|", "; ".join(f"{k} {round(v, 2):,}" for k, v in table[key].items()))
for only in ("", "no new entry", "new entry used"):
    total = defaultdict(float)
    for key, row in table.items():
        if key[1] != "line 5a" and only in key[3]:
            for k, v in row.items():
                total[k] = max(total[k], v) if "max" in k else total[k] + v
    print("STATE AMOUNTS, ALL RUNS,", only or "every home", ":", "; ".join(f"{k} {round(v, 2):,}" for k, v in total.items()))
print("##### state income tax, change less main")
by = defaultdict(list)
for state, year, delta, fed, net, elect, conform in taxes:
    by[(state, "old years" if year < 2024 else "2024-26")].append((delta, fed, net))
for key in sorted(by):
    d = [x[0] for x in by[key]]; f = [x[1] for x in by[key]]; n = [x[2] for x in by[key]]
    print("|", *key, f"| homes {len(d)} | state tax moved {sum(abs(x) > 1 for x in d)} | from {min(d):,.2f} to {max(d):,.2f} | sum {sum(d):,.0f} | federal moved {sum(abs(x) > 1 for x in f)} | net income from {min(n):,.2f} to {max(n):,.2f}")
print("##### further:", len(further))
for r in sorted(further, key=lambda r: -abs(r["now"] - r["law"]) + abs(r["main"] - r["law"]))[:60]:
    print(json.dumps(r))
print("##### still wrong now:", len(wrong))
seen = defaultdict(int)
for r in wrong:
    key = (r["run"], r["what"]); seen[key] += 1
    if seen[key] <= 6:
        print(json.dumps(r))
print("still wrong by run and kind:", {"|".join(k): v for k, v in seen.items()})
print("##### the named homes")
for name, homes, years, _ in groups():
    if name.startswith("named"):
        for year in years:
            for i, h in enumerate(homes):
                t = target[h["state"]]
                m, c = main[f"{name}|{year}"], change[f"{name}|{year}"]
                print(h["state"], year, h["wages"], t, "main", round(m[t][i], 2), "now", round(c[t][i], 2), "state tax", round(m["state_income_tax"][i], 2), round(c["state_income_tax"][i], 2))
print("COUNT SUMMARY:", "done" if skipped <= 60 and compared > 9_000 else "VOID", "compared", compared, "skipped", skipped)
sys.exit(0 if skipped <= 60 and compared > 9_000 else 1)
