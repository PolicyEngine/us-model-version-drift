"""report.py PART COMPARISON.jsonl KEEP_FOLDER OUT_FOLDER: counts for the log; net incomes, seconds and types for the results file."""
import collections, json, statistics, sys
from pathlib import Path

part, lines, keep, out = sys.argv[1], [json.loads(x) for x in open(sys.argv[2])], Path(sys.argv[3]), Path(sys.argv[4])
homes = [x for x in lines if x["kind"] == "summary"]; moves = [x for x in lines if x["kind"] != "summary"]
print(part, "homes by status", dict(collections.Counter(x["status"] for x in homes)), "| the same in every cell", sum(x["status"] == "compared" and not x["differences"] for x in homes),
      "| with a difference", sum(x["status"] == "compared" and x["differences"] > 0 for x in homes))
print("differences by sort", dict(collections.Counter(x["kind"] for x in moves)), "| warnings", sum("warnings" in x["path"][:1] or "warnings" in x["path"][:2] for x in moves))
done = [x for x in homes if x["status"] == "compared"]
if done:
    a, b = sum(x["before_seconds"] for x in done), sum(x["after_seconds"] for x in done)
    print(f"seconds a home: before {a / len(done):.2f}, after {b / len(done):.2f}, change {100 * (b / a - 1):+.1f}% (all {len(done)})")
    if len(done) > 1:
        a, b = a - done[0]["before_seconds"], b - done[0]["after_seconds"]; n = len(done) - 1
        print(f"without the first home: before {a / n:.2f}, after {b / n:.2f}, change {100 * (b / a - 1):+.1f}%")
    print(f"median seconds a home: before {statistics.median(x['before_seconds'] for x in done):.2f}, after {statistics.median(x['after_seconds'] for x in done):.2f}")
for x in homes:
    for side in ("before", "after"):
        if side + "_stored" in x:
            s = x[side + "_stored"]
            print("stored", side, x["year"], x["home"], "| cached", s["cached"], "| keys", s["keys_in_cache"], "| cells", s["cells"], f"| read {s['read_seconds']:.3f} s | cached against calculated", len(s["cached_against_calculated"]),
                  "| request route against stored", len(s["request_route_against_stored"]), s["cached_against_calculated"][:3], s["request_route_against_stored"][:3])
for x in homes:
    for side in ("before", "after"):
        if side + "_calculate_route" in x:
            print("route /calculate, no blanks filled |", side, x["year"], x["home"], x[side + "_calculate_route"])
nets = []
with (keep / "before.jsonl").open() as old, (keep / "after.jsonl").open() as new:
    for left, right in zip(old, new):
        left, right = json.loads(left), json.loads(right); row = {"case": left["case"], "seconds": [left["seconds"], right["seconds"]]}
        for side, value in (("before", left), ("after", right)):
            if "answer" in value:
                household = value["answer"]["household"]
                row[side] = {name: list(next(iter(household["households"].values())).get(name, {}).values()) for name in ("household_net_income", "household_benefits", "household_tax")}
                row[side + "_rates"] = {who: list(one["marginal_tax_rate"].values())[0] for who, one in household["people"].items() if "marginal_tax_rate" in one}
                row[side + "_revenue"] = {name: list(values.values())[0] for one in household.get("tax_units", {}).values() if isinstance(one, dict) for name, values in one.items()
                                          if name.startswith("tob_revenue_") or name in ("employer_ss_tax_income_tax_revenue", "employer_medicare_tax_income_tax_revenue")}
                row[side + "_child_care"] = {name: list(one["mn_ccap"].values())[0] for name, one in household.get("spm_units", {}).items() if isinstance(one, dict) and "mn_ccap" in one}
                row[side + "_warnings"] = value["answer"]["warnings"][:40]
                row[side + "_warning_count"] = len(value["answer"]["warnings"])
                row[side + "_cells"] = sum(len(v) for group in household.values() if isinstance(group, dict) for one in group.values() if isinstance(one, dict) for v in one.values() if isinstance(v, dict))
                row[side + "_null"] = sum(x is None for group in household.values() if isinstance(group, dict) for one in group.values() if isinstance(one, dict) for v in one.values() if isinstance(v, dict) for x in v.values())
            else:
                row[side] = value.get("error", "unsupported")
        nets.append(row)
(out / f"nets-{part}.json").write_text(json.dumps(nets))
for x in homes:
    print(x["year"], x["country"], x["home"], "|", x["status"], "|", x["differences"], "differences |", f"{x['before_seconds'] or 0:.1f} s, {x['after_seconds'] or 0:.1f} s", x.get("before_error", "")[:200], x.get("after_error", "")[:200])
