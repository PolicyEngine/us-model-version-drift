"""Pickle a scale with the pre-change class, to read with the changed one."""
import sys, pickle, rv_common
rv_common.replace()
from policyengine_core.parameters import ParameterScale, ParameterNode
s = ParameterScale("tax", {"brackets": [{"threshold": {"2015-01-01": t}, "rate": {"2015-01-01": r}} for t, r in ((0, .2), (50, .4))]}, "tax.yaml")
assert not hasattr(s, "_file_duplicates")
pickle.dump(s, open(sys.argv[1], "wb"))
