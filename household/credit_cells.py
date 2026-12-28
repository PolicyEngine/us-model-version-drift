"""credit_cells.py PART KEEP: the state credit's own cell beside the state's sum of refundable credits, before and after."""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rate_homes

part, keep = sys.argv[1], Path(sys.argv[2])


def read(name):
    f = keep / name
    return {row["home"]: row for row in map(json.loads, f.open())} if f.is_file() else {}


for name, code, home, policy, asks in rate_homes.cases(part):
    own = next((x for x in asks.get("tax_units", ()) if x.endswith("_refundable_credits") and x != "state_refundable_credits"), None)
    for service in ("api", "sim"):
        for side in ("before", "after"):
            row = read(f"{service}-{side}.jsonl").get(name)
            for which in ("plain", "full"):
                if not row or "answer" not in row[which]:
                    print(service, side, which, name, "NO ANSWER"); continue
                doc = row[which]["answer"]["household"]
                cell = lambda plural, variable: next(iter(doc[plural].values())).get(variable, {}).get(rate_homes.YEAR, "absent")
                first = [cell("tax_units", own), cell("tax_units", "state_refundable_credits")] if own else ["-", "-"]
                print(" | ".join(map(str, (service, side, which, name, *first, cell("households", "household_net_income"), cell("people", "marginal_tax_rate"), "" if not own else "SAME" if first[0] == first[1] else "DIFFERENT"))))
