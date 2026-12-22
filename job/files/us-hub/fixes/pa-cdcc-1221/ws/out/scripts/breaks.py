"""Break each part of the change in one line, run the Pennsylvania credit cases, and restore the file."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import REPO, TESTS, WS, YAML, fresh

V = REPO / "policyengine_us/variables/gov"
CREDIT = V / "states/pa/tax/income/credits/pa_cdcc.py"
ELIGIBLE = V / "irs/credits/cdcc/cdcc_eligible.py"
CASES = TESTS / "policy/baseline/gov/states/pa/tax/income/credits/pa_cdcc.yaml"
GATE = 'receives_federal_credit = tax_unit("cdcc", period) > 0'
BREAKS = [
    ("none", CREDIT, "", ""),
    ("drop the federal credit test", CREDIT, "return receives_federal_credit * p.match", "return p.match"),
    ("test the federal credit before its limit", CREDIT, GATE, GATE.replace('"cdcc"', '"cdcc_potential"')),
    ("let a zero federal credit pass", CREDIT, GATE, GATE.replace("> 0", ">= 0")),
    ("ask for more than $10 of federal credit", CREDIT, GATE, GATE.replace("> 0", "> 10")),
    ("ask for the whole federal credit", CREDIT, GATE, 'receives_federal_credit = tax_unit("cdcc", period) >= tax_unit("cdcc_potential", period)'),
    ("match the federal credit after its limit", CREDIT, 'uncapped_credit = tax_unit("pre_obbba_cdcc_potential", period)', 'uncapped_credit = tax_unit("cdcc", period)'),
    ("use the 2026 federal rates", CREDIT, '"pre_obbba_cdcc_potential"', '"cdcc_potential"'),
    ("drop the match", CREDIT, "* p.match *", "*"),
    ("let a claimable filer have dependents", ELIGIBLE, " & ~filer_is_dependent", ""),
]
(WS / "out/breaks").mkdir(parents=True, exist_ok=True)
for number, (name, path, old, new) in enumerate(BREAKS):
    before = path.read_text()
    if old:
        assert before.count(old) == 1, (name, before.count(old))
    path.write_text(before.replace(old, new) if old else before)
    try:
        code, log = fresh(YAML, CASES)
    finally:
        path.write_text(before)
    (WS / f"out/breaks/{number}.log").write_text(log)
    print(f"== {number} {name}: rc {code}")
    print("\n".join(line[:260] for line in log.splitlines() if line.startswith(("FAILED", "ERROR")) or " passed" in line or " failed" in line), flush=True)
