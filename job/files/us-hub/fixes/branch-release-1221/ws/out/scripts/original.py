"""Run the property test on the original formulas, to show that it fails there.

The test file imports the helpers this change adds, so stand-ins with the same
names are put in the original period_branch module; the property test itself
uses none of them.
"""

import os
import sys

W = "/w/us-hub/fixes/branch-release-1221/ws"
ORIGINAL = f"{W}/tmp/orig"
sys.path[:] = [ORIGINAL] + [p for p in sys.path if p != f"{W}/repo"]

import policyengine_us
import policyengine_us.tools.period_branch as module
import pytest

assert policyengine_us.__file__.startswith(ORIGINAL), policyengine_us.__file__
for name in ("release_branch", "released", "temporary_override_branch"):
    assert not hasattr(module, name)
    setattr(module, name, None)

test = f"{W}/tmp/original_tests/test_released_temporary_branches.py"
os.makedirs(os.path.dirname(test), exist_ok=True)
with open(f"{W}/repo/policyengine_us/tests/core/test_released_temporary_branches.py") as f:
    text = f.read()
with open(test, "w") as f:
    f.write(text)
status = pytest.main(
    [test, "-q", "-k", "dropped_branches", "--no-header", "-p", "no:cacheprovider", "--tb=line", "-rfp", "--rootdir", os.path.dirname(test)]
)
print("tree", policyengine_us.__file__, "status", status)
