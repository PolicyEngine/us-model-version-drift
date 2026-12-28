# Reading only: which of the UK model's "was it supplied" inputs are plain (no formula, adds or subtracts).
import re, pathlib
U = pathlib.Path("fixes/blank-entries-api/compare-final/read/uk301/policyengine_uk")
text = (U / "utils/supplied_inputs.py").read_text(); names = re.findall(r'"(\w+)"', text[text.index("SUPPLIED_INPUT_VARIABLES = "):text.index("REQUIRED_STORED")])
CL = re.compile(r"^class (\w+)\(.*Variable\):\n((?:[ \t]+.*\n|[ \t]*\n)*)", re.M)
found = {}
for f in (U / "variables").rglob("*.py"):
    for m in CL.finditer(f.read_text()):
        found[m.group(1)] = (str(f.relative_to(U)), bool(re.search(r"^    (def formula|adds\b|subtracts\b)", m.group(2), re.M)), re.findall(r"default_value = (.*)", m.group(2)))
for n in names:
    if n in found and not found[n][1]: print("PLAIN", n, found[n][0], found[n][2])
print("formula:", [n for n in names if n in found and found[n][1]]); print("not found:", [n for n in names if n not in found])
