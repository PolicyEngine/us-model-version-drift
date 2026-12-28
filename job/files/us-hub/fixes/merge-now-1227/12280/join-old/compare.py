"""compare.py <before.json> <after.json>: counts only, and at most a few rows."""
import collections, json, sys
old, new = (json.load(open(p)) for p in sys.argv[1:3])
print("== marital units that the helper builds, before and after")
for kind in ("blank", "roles", "parents"):
    rows = [(a, b) for a, b in zip(old["pairs"], new["pairs"]) if a[0] == kind]; assert all(a[1] == b[1] for a, b in rows)
    moved = [(a, b) for a, b in rows if a[2] != b[2]]
    couples = sum(isinstance(b[2], dict) and any(len(u["members"]) == 2 for u in b[2].values()) for _, b in rows)
    size = lambda r: len(r[2]) if isinstance(r[2], dict) else -1
    print(f"{kind}: {len(rows)} homes, {couples} with a couple after, {len(moved)} differ ({sum(size(b) < size(a) for a, b in moved)} newly paired, {sum(size(b) > size(a) for a, b in moved)} newly apart)")
    for a, b in moved[:3]: print("   ", json.dumps(a[1])[:700], "| before", list(a[2]) if isinstance(a[2], dict) else a[2], "| after", list(b[2]) if isinstance(b[2], dict) else b[2])
print("== New Mexico homes, 2025: rebate and everything after it")
table = collections.OrderedDict()
for a, b in zip(old["homes"], new["homes"]):
    assert (a["kind"], a["tenure"], a["ages"]) == (b["kind"], b["tenure"], b["ages"])
    t = table.setdefault((a["kind"], a["tenure"]), collections.Counter()); t["homes"] += 1
    x, y = sum(a["nm_property_tax_rebate"]), sum(b["nm_property_tax_rebate"]); t["before"] += x; t["after"] += y
    t["up"] += y > x + .01; t["down"] += y < x - .01
    t["gain"] += a["nm_net_capital_gains_deduction"] != b["nm_net_capital_gains_deduction"]
    t["net moved without the rebate"] += abs(a["net"] - b["net"]) > .02 and abs(x - y) <= .01
    t["net moved by another amount"] += abs((b["net"] - a["net"]) - (y - x)) > .05
    if a["joint"] is not None:
        law = [b["joint"] / 2 if age >= 65 else 0 for age in b["ages"]]; far = lambda r: sum(abs(p - q) for p, q in zip(r["nm_property_tax_rebate"], law))
        t["at law before"] += far(a) < .02; t["at law after"] += far(b) < .02; t["farther after"] += far(b) > far(a) + .01; t["nearer after"] += far(b) < far(a) - .01
for key, t in table.items(): print(" | ".join(key), {k: round(v, 2) for k, v in t.items()})
rows = [(a, b) for a, b in zip(old["homes"], new["homes"]) if a["kind"] in ("single", "joint", "two singles") and a["nm_property_tax_rebate"] != b["nm_property_tax_rebate"]]
print("not separate, moved:", len(rows)); [print("   ", {k: a[k] for k in ("kind", "tenure", "ages", "nm_modified_gross_income")}, a["nm_property_tax_rebate"], "->", b["nm_property_tax_rebate"]) for a, b in rows[:4]]
rows = [(a, b) for a, b in zip(old["homes"], new["homes"]) if abs((b["net"] - a["net"]) - (sum(b["nm_property_tax_rebate"]) - sum(a["nm_property_tax_rebate"]))) > .05]
[print("   net:", a, "->", b) for a, b in rows[:4]]
