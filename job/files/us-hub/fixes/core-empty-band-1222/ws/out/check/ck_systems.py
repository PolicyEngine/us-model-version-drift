"""Every scale in the parameters of the built US or UK system, at every date they name, one line each."""
import sys, importlib, warnings, time
warnings.simplefilter("ignore")
country, target = sys.argv[1:3]
import policyengine_core
from policyengine_core.parameters import ParameterScale
from rp_describe import describe, days
began = time.time()
system = importlib.import_module(f"policyengine_{country}").CountryTaxBenefitSystem()
scales = [d for d in system.parameters.get_descendants() if isinstance(d, ParameterScale)]
n = 0
with open(target, "w") as out:
    for s in scales:
        for day in days(s):
            print("TREE", country.upper(), "system", s.name, day, describe(s, day), file=out); n += 1
print(country, policyengine_core.__file__.split("/w/")[-1], "scales", len(scales), "reads", n, "seconds", round(time.time() - began))
