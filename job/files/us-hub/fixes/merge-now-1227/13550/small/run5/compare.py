"""compare.py <folder with main.json before.json now.json> <folder with homes.py>: 12 or 0 months of each version against the lawful months."""
import collections, json, sys
sys.path.insert(0, sys.argv[2]); sys.dont_write_bytecode = True
import homes as H
N = ("main", "before", "now"); R = {n: json.load(open(f"{sys.argv[1]}/{n}.json")) for n in N}
MAKE = {"adults": H.adults, "young": H.young, "unnamed": H.unnamed, "yearly": H.yearly, "monthly": H.monthly, "birthdays": H.birthdays, "blank": H.blank}
def text(h):
    w = h["worker"]; s = f"age {w['age']}, pay {w['pay']}" + "".join(f", {k} {w[k]}" for k in ("ssdi", "pension", "ages") if w.get(k))
    return s + (f", spouse {h['spouse']['pay']}" if h["spouse"] else "") + (f", {h['kids']} children" if h["kids"] else "") + (f", parents {[p['pay'] for p in h['parents']]}" if h["parents"] else "") + (f", {h['siblings']} siblings" if h["siblings"] else "")
rows = []
for y in (2025, 2026):
    for name, make in MAKE.items():
        for i, h in enumerate(make(y)):
            k = f"{y} {name}"; rows.append({"y": y, "set": name, "h": h, "i": i, "law": H.law(h), **{n: 12 * R[n][k]["yes"][i] for n in N}, "net": {n: R[n][k]["net"][i] for n in N}, "beside": {n: 12 * R[n][k + " beside"]["yes"][i] for n in N}})
print(len(rows), "homes and years;", sum(r["set"] in ("adults", "young") for r in rows), "ordinary ones")


def table(title, key, some):
    print(f"\n## {title}\nkind | number | nearest answer on main, before, now | main -> before: nearer, further | main -> now | before -> now (months)")
    groups = collections.OrderedDict((k, [r for r in some if key(r) == k]) for k in sorted({key(r) for r in some})); groups["all"] = some
    for k, g in groups.items():
        cells = []
        for a, b in (("main", "before"), ("main", "now"), ("before", "now")):
            d = [abs(r[a] - r["law"]) - abs(r[b] - r["law"]) for r in g]; n, f = [x for x in d if x > 0], [-x for x in d if x < 0]
            cells.append(f"nearer {len(n)} (most {max(n, default=0)}), further {len(f)} (most {max(f, default=0)}), same distance {sum(r[a] != r[b] for r in g) - len(n) - len(f)}")
        print(k, "|", len(g), "|", *(sum(abs(r[n] - r["law"]) <= 6 for r in g) for n in N), "|", " | ".join(cells))


table("Ordinary homes", lambda r: r["h"]["kind"], [r for r in rows if r["set"] in ("adults", "young")])
for s in ("unnamed", "yearly", "monthly", "birthdays", "blank"): table("Set " + s, lambda r: r["h"]["kind"], [r for r in rows if r["set"] == s])
table("Set yearly beside a family with monthly pay", lambda r: r["h"]["kind"], [{**r, **r["beside"]} for r in rows if r["set"] == "yearly"])
table("Set monthly beside a family with a yearly entry", lambda r: r["h"]["kind"], [{**r, **r["beside"]} for r in rows if r["set"] == "monthly"])
print("\n## Does another household in the calculation change a result?")
for n in N:
    d = [r for r in rows if r[n] != r["beside"][n]]; print(n, len(d), "of", len(rows), dict(collections.Counter(r["set"] for r in d)))
    for r in d[:6]: print("   ", r["y"], r["set"], text(r["h"]), "| together", r[n], "beside", r["beside"][n], "law", r["law"])
for n in N:
    bad = 0
    for y in (2025, 2026):
        for name, make in MAKE.items():
            hs = make(y); step = max(1, len(hs) // 6); a = R[n][f"{y} {name} alone"]; b = R[n][f"{y} {name}"]["yes"][::step][:6]; bad += sum(p != q for p, q in zip(a, b))
    print(n, "a home alone and the same home among the others differ:", bad, "of 84")
    d = [(y, h, R[n][f"{y} adults"]["yes"][i], x) for y in (2025, 2026) for i, (h, x) in enumerate(zip(H.adults(y), R[n][f"{y} adults beside a yearly entry"]["yes"])) if x != R[n][f"{y} adults"]["yes"][i]]
    print(n, "adults with wages only, beside a family with a yearly ssi_earned_income:", len(d), "of 600 change;", sum(12 * p == 0 and H.law(h) == 0 for _, h, p, _ in d), "of them leave the lawful no")
print("\n## Further from the law now than on main")
far = [r for r in rows if abs(r["now"] - r["law"]) > abs(r["main"] - r["law"])]; print(len(far))
for r in far[:100]: print("FAR", r["y"], r["set"], r["h"]["kind"], "|", text(r["h"]), f"| main {r['main']} before {r['before']} now {r['now']} law {r['law']}")
print("\n## Further from the law now than before")
far = [r for r in rows for v in (r, {**r, **r["beside"]}) if abs(v["now"] - r["law"]) > abs(v["before"] - r["law"])]; print(len(far))
for r in far[:40]: print("WORSE", r["y"], r["set"], r["h"]["kind"], "|", text(r["h"]), f"| main {r['main']} before {r['before']} now {r['now']} law {r['law']}")
print("\n## Not the nearest answer now, by set and kind")
off = [r for r in rows if abs(r["now"] - r["law"]) > 6]; print(len(off), collections.Counter((r["set"], r["h"]["kind"]) for r in off).most_common(30)); seen = collections.Counter()
for r in off:
    seen[r["h"]["kind"]] += 1
    if seen[r["h"]["kind"]] <= 5: print("OFF", r["y"], r["set"], r["h"]["kind"], "|", text(r["h"]), f"| main {r['main']} before {r['before']} now {r['now']} law {r['law']}")
print("\n## Birthdays 2026, $95,000 and the limits: main, before, now, law")
for r in rows:
    if r["set"] == "birthdays" and r["y"] == 2026 and r["h"]["worker"]["pay"] in (95000, 90549.99, 90550, 109739.99, 109740): print(r["h"]["id"], r["h"]["kind"], r["h"]["worker"]["pay"], "|", r["main"], r["before"], r["now"], r["law"])
NEW = {"uneven": H.uneven, "uneven_ages": H.uneven_ages, "limits": H.limits, "zero": H.zero, "once": H.once, "no_year": H.no_year, "partial": H.partial, "rounded": H.rounded}
fresh = []
for y in (2025, 2026):
    for name, make in NEW.items():
        for i, h in enumerate(make(y)):
            k = f"{y} {name}"; at = lambda n, key, part="yes": 12 * R[n][key][part][i]
            fresh.append({"y": y, "set": name, "h": h, "i": i, "law": H.law(h), **{n: at(n, k) for n in N}, "net": {n: R[n][k]["net"][i] for n in N}, "together": {n: at(n, k, "together") for n in N},
                          "beside": {n: at(n, k + " beside") for n in N}, "zero": {n: at(n, k + " beside zero") for n in N}})
print("\n########## PAY BY MONTH AND ENTERED AGES:", len(fresh), "homes, each in a calculation of its own")
short = lambda r: f"{r['y']} {r['set']} {r['h']['kind']} | {text(r['h'])}" + "".join(f", {k} {r['h']['worker'][k]}" for k in ("wages", "blank") if k in r["h"]["worker"]) + (", school" if r["h"]["worker"]["student"] else "") + f" | main {r['main']} before {r['before']} now {r['now']} law {r['law']}"
for s in NEW: table("New set " + s + ", each alone", lambda r: r["h"]["kind"], [r for r in fresh if r["set"] == s])
for s in NEW: table("New set " + s + ", beside a family with a yearly entry", lambda r: r["h"]["kind"], [{**r, **r["beside"]} for r in fresh if r["set"] == s])
print("\n## Does another household in the calculation change a result? Alone against together, beside a yearly entry, beside a yearly zero")
for n in N:
    for other in ("together", "beside", "zero"):
        d = [r for r in fresh if r[n] != r[other][n]]; print("OTHERS", n, other, len(d), "of", len(fresh), dict(collections.Counter(r["set"] for r in d)))
        if n == "now" or other == "beside" and n == "before":
            for r in d[:14]: print("   ", short(r), f"| {other} {r[other][n]}")
for a, b in (("main", "now"), ("before", "now"), ("main", "before")):
    for where_ in ("alone", "beside", "zero"):
        v = [r if where_ == "alone" else {**r, **r[where_]} for r in fresh]; far = [r for r in v if abs(r[b] - r["law"]) > abs(r[a] - r["law"])]; near = [r for r in v if abs(r[b] - r["law"]) < abs(r[a] - r["law"])]
        print("MOVES", a, "->", b, where_, "nearer", len(near), dict(collections.Counter(r["set"] for r in near)), "| further", len(far), dict(collections.Counter(r["set"] for r in far)))
        if b == "now":
            seen = collections.Counter()
            for r in far:
                seen[r["set"]] += 1
                if seen[r["set"]] <= 8: print("   FURTHER", short(r))
print("\n## January at the limit: main, before, now alone | before, now beside a yearly entry | now beside a yearly zero | law")
for r in fresh:
    if r["set"] == "limits": print("LIMIT", r["y"], r["h"]["id"], r["main"], r["before"], r["now"], "|", r["beside"]["before"], r["beside"]["now"], "|", r["zero"]["now"], "|", r["law"])
for a, b in (("main", "now"), ("before", "now")):
    d = [(abs(r["net"][b] - r["net"][a]), r) for r in fresh if abs(r["net"][b] - r["net"][a]) > 1]
    if d: x, r = max(d, key=lambda t: t[0]); print("NET", a, "->", b, len(d), "homes, most", round(x, 2), "|", short(r), r["net"])
print("\n## Largest change of net income a year, by set")
for s in MAKE:
    for a, b in (("main", "now"), ("before", "now")):
        d = [(abs(r["net"][b] - r["net"][a]), r) for r in rows if r["set"] == s and abs(r["net"][b] - r["net"][a]) > 1]
        if d: x, r = max(d, key=lambda t: t[0]); print(s, a, "->", b, len(d), "homes, most", round(x, 2), "|", r["y"], text(r["h"]), r["net"], "months", r[a], r[b], "law", r["law"])
