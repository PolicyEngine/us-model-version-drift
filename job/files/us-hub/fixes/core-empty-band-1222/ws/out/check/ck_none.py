"""What combine_bracket does with each way of saying "no upper limit"."""
import policyengine_core
from policyengine_core.taxscales import MarginalRateTaxScale
print(policyengine_core.__file__)
for limit in ("left out", False, None, 0, 60):
    s = MarginalRateTaxScale(); s.add_bracket(0, .1); s.add_bracket(50, .2)
    try: s.combine_bracket(.01, 0, *([] if limit == "left out" else [limit])); print("  limit", limit, "->", s.thresholds, [round(r, 3) for r in s.rates])
    except Exception as e: print("  limit", limit, "->", type(e).__name__, e)
