"""Compare Pyright's errors in the changed files with the listed ones: pyright_diff.py <report.json> <root> <baseline>."""
import json, sys
from collections import Counter
sys.path.insert(0, sys.argv[2])
from pathlib import Path
from scripts.rules.pyright import errors_in_report
root = Path(sys.argv[2])
errors = errors_in_report(json.load(open(sys.argv[1])), root)
names = {"policyengine_core/data_storage/on_disk_storage.py", "policyengine_core/tools/simulation_dumper.py", "tests/core/test_dump_restore.py"}
listed = Counter(x.rstrip("\n") for x in open(sys.argv[3]) if x.split(" :: ")[0] in names)
found = Counter(e.baseline_entry for e in errors)
print("errors", sum(found.values()), "listed", sum(listed.values()))
for e in errors:
    if e.baseline_entry in found - listed: print("NEW", "\n".join(e.describe("new")))
for entry in (listed - found).elements(): print("GONE", entry)
