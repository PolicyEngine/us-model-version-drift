"""rv_uk.py with a closed band kept at zero width in its own place."""
import math, runpy
from policyengine_core.parameters import ParameterScale
orig = ParameterScale._get_at_instant
def keep(self, instant):
    scale = orig(self, instant)
    name = {"MarginalRateTaxScale": "rate", "SingleAmountTaxScale": "amount"}.get(type(scale).__name__)
    if name is None: return scale
    rows = []
    for i, b in enumerate(b.get_at_instant(instant)._children for b in self.brackets):
        if name in b and "threshold" in b: rows.append((b["threshold"], i, b[name] * b.get("base", 1.0) if name == "rate" else b[name]))
    ts = [r[0] for r in rows if math.isfinite(r[0])]
    if len(set(ts)) < len(ts):
        rows.sort(key=lambda r: r[:2]); scale.thresholds = [r[0] for r in rows]; setattr(scale, name + "s", [r[2] for r in rows])
    return scale
ParameterScale._get_at_instant = keep
runpy.run_path(__file__.replace("rv_uk_keep", "rv_uk"), run_name="__main__")
