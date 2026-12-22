"""Run the files outside gov/states/pa that contain "PA" or "Pennsylvania" and that readers.py did not pick."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import TESTS, WS, YAML, fresh

files = [TESTS / f for f in (WS / "out/readers/files_more.txt").read_text().split()]
print(len(files), "YAML files")
worst = 0
for start in range(0, len(files), 6):
    code, log = fresh(YAML, *files[start:start + 6])
    worst = max(worst, code)
    (WS / f"out/readers/more{start // 6}.log").write_text(log[-400_000:])
    print(f"== files {start + 1} to {min(start + 6, len(files))}: rc {code}")
    print("\n".join(line[:260] for line in log.splitlines() if line.startswith(("FAILED", "ERROR")) or " passed" in line or " failed" in line), flush=True)
sys.exit(worst)
