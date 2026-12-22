"""Write pickles with one version of Core, or read them with the changed one."""
import math, pickle, sys, warnings
warnings.simplefilter("ignore"); sys.setrecursionlimit(100_000)
from policyengine_core.parameters import ParameterScale, load_parameter_file
import policyengine_core, importlib.metadata
S, D = "2015-01-01", "2026-01-01"
UK = "/w/uk/policyengine_uk/parameters"
def text(s, d):
    try: x = s(d)
    except ValueError as e: return str(e)
    return type(x).__name__, x.thresholds, getattr(x, "rates", getattr(x, "amounts", None))
if sys.argv[1] == "write":
    s = ParameterScale("tax", {"brackets": [{"threshold": {S: t}, "rate": {S: r}} for t, r in ((0, .2), (50, .4), (80, .5))]}, "tax.yaml")
    uk = load_parameter_file(UK, "")
    pickle.dump(s, open(sys.argv[2] + ".scale", "wb")); pickle.dump(uk, open(sys.argv[2] + ".uk", "wb"))
    scales = [d for d in uk.get_descendants() if isinstance(d, ParameterScale)]
    pickle.dump([text(x, D) for x in scales], open(sys.argv[2] + ".answers", "wb"))
    print("wrote with", policyengine_core.__file__.split("/tmp/")[-1])
else:
    s = pickle.load(open(sys.argv[2] + ".scale", "rb"))
    print(sys.argv[2].split("/")[-1], "| read:", text(s, D), end=" ")
    for name, scale in (("scale", s), ("clone", s.clone())):
        scale[1].threshold.update(start=D, value=0); print("|", name, "with a closed band:", text(scale, D), end=" ")
    uk = pickle.load(open(sys.argv[2] + ".uk", "rb")); scales = [d for d in uk.get_descendants() if isinstance(d, ParameterScale)]
    old = pickle.load(open(sys.argv[2] + ".answers", "rb")); print("| UK tree:", len(scales), "scales, same as the older Core read:", sum(repr(text(x, D)) == repr(o) for x, o in zip(scales, old)))
    b = uk.gov.hmrc.income_tax.rates.uk; b[1].threshold.update(start=D, value=0); print("   UK basic rate limit 0:", text(b, D))
