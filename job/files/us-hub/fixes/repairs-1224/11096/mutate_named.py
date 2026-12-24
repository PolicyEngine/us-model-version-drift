"""Run the changed tests with each rule broken in turn, on the runner's own checkout."""
import pathlib, re, subprocess, sys
import policyengine_us, policyengine_core

PACKAGE = pathlib.Path(policyengine_us.__file__).parent
REPO = PACKAGE.parent
CORE = pathlib.Path(policyengine_core.__file__).parent.parent
D = "gov/states/wa/dor/property_tax_exemption/senior_disabled"
OUTPUT = PACKAGE / f"variables/{D}/wa_pte_additional_regular_tax_exempt_assessed_value.py"
REPORTED = PACKAGE / f"variables/{D}/income/wa_pte_reported_tier.py"
EXTEND = PACKAGE / "data/economic_assumptions.py"
YAML = f"policyengine_us/tests/policy/baseline/{D}/wa_pte_additional_regular_tax_exempt_assessed_value.yaml"
NEW = {"tier1_no_income": "Tier 1 entered without an income report", "tier2_no_income": "Tier 2 entered without an income report",
       "tier_2024_only": "A tier entered for 2024 collections", "zero_income": "With no tier entered, a reported income of zero"}
TMP = pathlib.Path("/w/tmp/cases")
TMP.mkdir(parents=True, exist_ok=True)
blocks = re.split(r"^(?=- name:)", (REPO / YAML).read_text(), flags=re.M)
for file, start in NEW.items():
    found = [block for block in blocks if block.startswith("- name: " + start)]
    assert len(found) == 1, (start, len(found))
    (TMP / f"{file}.yaml").write_text(found[0])
PY = "policyengine_us/tests/microsimulation/data/test_extend_single_year_dataset.py"
PATHS = f"import sys; sys.path[:0]=['{CORE}','{REPO}']; "
RUN_YAML = PATHS + (f"from policyengine_core.tools.test_runner import run_tests; from policyengine_us import CountryTaxBenefitSystem; "
                    f"sys.exit(run_tests(CountryTaxBenefitSystem(), {[str(TMP / (file + '.yaml')) for file in NEW]}, {{'verbose': False}}))")
RUN_PY = PATHS + f"import pytest; sys.exit(pytest.main(['-q','-p','no:cacheprovider','--rootdir={REPO}','{REPO}/{PY}','-k','claim_year_reports']))"

TIER_LINE = '        tier = tax_unit("wa_pte_reported_tier", period)\n'
CASES = [
    ("nothing broken, YAML", None, None, None, RUN_YAML),
    ("the output also requires this year's income report", OUTPUT, TIER_LINE,
     TIER_LINE + '        income = claim_year_report(tax_unit, "wa_pte_reported_combined_disposable_income", period)\n'
     '        tier = where((income != 0) | ~np.signbit(income), tier, 0)\n', RUN_YAML),
    ("a tier entered for one year carries into the next", REPORTED, "        person = tax_unit.members\n",
     '        if has_input_for_period(tax_unit.simulation, "wa_pte_reported_tier", period.last_year):\n'
     '            return tax_unit("wa_pte_reported_tier", period.last_year)\n        person = tax_unit.members\n', RUN_YAML),
    ("a reported income of zero is treated as missing", REPORTED, "(income != 0) | ~np.signbit(income)", "income != 0", RUN_YAML),
    ("Tier 2 entered is read as Tier 1", OUTPUT, TIER_LINE, TIER_LINE + "        tier = where(tier == 2, 1, tier)\n", RUN_YAML),
]
print("core", CORE)
for label, path, old, new, code in CASES:
    before = path.read_text() if path else None
    if path:
        assert before.count(old) == 1, (label, before.count(old))
        path.write_text(before.replace(old, new))
    try:
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    finally:
        if path:
            path.write_text(before)
    text = done.stdout + done.stderr
    print(f"\n### {label}: exit {done.returncode}")
    failed = [line[:260] for line in text.splitlines() if line.startswith(("FAILED", "ERROR")) or re.search(r"\b\d+ (passed|failed)\b", line)]
    print("\n".join(failed) or text[-1500:], flush=True)
