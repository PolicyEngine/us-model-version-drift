"""Count the test cases in the files listed in out/readers/files.txt, and say why each file is in the list."""
import re
import subprocess
import sys

ws = sys.argv[1]
TESTS = "policyengine_us/tests"
# The two patterns out/scripts/readers.py used to pick the files.
NAMES = re.compile(r"""(state_code(_str)?|state_name|state): *"?PA"?( |$|,|\})|state_fips: 42|"PA"|'PA'|pa_""", re.M)
READS = re.compile(r"\b(pa_cdcc|pa_refundable_tax_credits|taxsim_state_cdcc|state_cdcc|state_refundable_credits|household_refundable_state_tax_credits|household_state_income_tax)\b")
PA_WORD = re.compile(r"\bPA\b|\bpa_|Pennsylvania|state_fips: 42")
files = [f.strip() for f in open(f"{ws}/out/readers/files.txt") if f.strip()]
total = case_pa = case_pa_or_read = 0
neither, loose = [], []
for f in files:
    text = subprocess.run(
        ["git", "-C", f"{ws}/repo", "show", f"HEAD:{TESTS}/{f}"],
        capture_output=True, text=True, check=True,
    ).stdout
    cases = re.split(r"(?m)^- +(?=[A-Za-z_]+:)", text)[1:]
    total += len(cases)
    case_pa += sum(bool(PA_WORD.search(c)) for c in cases)
    case_pa_or_read += sum(bool(PA_WORD.search(c) or READS.search(c)) for c in cases)
    if not (NAMES.search(text) or READS.search(text)):
        neither.append((f, len(cases)))
    elif not (PA_WORD.search(text) or READS.search(text)):
        loose.append((f, len(cases), NAMES.search(text).group(0)))
print("files", len(files), "cases", total, "| cases naming Pennsylvania", case_pa, "| or a changed variable (7 names)", case_pa_or_read)
print("files in the list only because of the shared folder:", len(neither), neither)
print("files matched only by a loose pattern:", len(loose), loose)
