# Every output of every partner contract case on this checkout: print each one that differs from the file, not just the first.
import collections, glob, sys
W = "/w/us-hub/fixes/refund-status-1222/ws"; R = W + "/repo"
sys.path.insert(0, R)
import policyengine_us
assert policyengine_us.__file__.startswith(R), policyengine_us.__file__
from policyengine_core.tools import test_runner as t
from policyengine_us import CountryTaxBenefitSystem
found, seen = [], collections.Counter()
check = t.YamlItem.check_variable
def every(self, name, expected, period, index=None, **kw):
    if isinstance(expected, dict): return check(self, name, expected, period, index, **kw)
    seen["outputs"] += 1
    try: return check(self, name, expected, period, index, **kw)
    except AssertionError as e: found.append((str(self.fspath).split("/partners/")[1], self.name, str(e).splitlines()[0][:260]))
t.YamlItem.check_variable = every
files = sorted(glob.glob(R + "/policyengine_us/tests/policy/baseline/partners/**/*.yaml", recursive=True))
code = t.run_tests(CountryTaxBenefitSystem(), files, {"verbose": False})
print("files", len(files), "outputs checked", seen["outputs"], "runner exit", code)
for row in found: print("DIFF", " | ".join(row))
print("RESULT", len(found), "outputs differ")
