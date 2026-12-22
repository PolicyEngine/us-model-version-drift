"""What a storage, a dump and a calculation do with arrays Core can't store."""
import os, tempfile, warnings
import numpy as np
import policyengine_core
from policyengine_core.country_template.entities import Household, Person
from policyengine_core.data_storage import OnDiskStorage
from policyengine_core.periods import MONTH, period
from policyengine_core.tools import simulation_dumper
from policyengine_core.variables import Variable
from policyengine_core.simulations import Simulation, Microsimulation
from tests.fixtures.disk_storage import build_simulation
warnings.simplefilter("ignore")
print("core", policyengine_core.__file__)
P = period("2026")

def attempt(name, action):
    try:
        value = action()
        print(f"{name}: {type(value).__name__} {getattr(value, 'dtype', '')} {value!r}"[:260])
    except Exception as error:
        print(f"{name}: {type(error).__name__}: {str(error)[:150]}")

def new():
    return OnDiskStorage(tempfile.mkdtemp(), preserve_storage_dir=True)

s = new(); attempt("fixed-width text put", lambda: s.put(np.array(["CA", "NY"]), P)); attempt("fixed-width text get", lambda: s.get(P))
strings = np.array(["CA", "NY"], dtype=np.dtypes.StringDType())
print("StringDType kind", strings.dtype.kind, "hasobject", strings.dtype.hasobject)
for name, value in {"StringDType": strings, "masked numbers": np.ma.array([1, 2], mask=[False, True]), "masked, none hidden": np.ma.array([1, 2]), "masked objects": np.ma.array(np.array(["a", "b"], dtype=object), mask=[False, True])}.items():
    s = new(); s.put(np.array([1.0, 2.0]), P)
    attempt(name + " put", lambda: s.put(value, P)); attempt(name + " then get", lambda: s.get(P))

class Members(Variable):
    value_type = str; entity = Household; definition_period = MONTH; label = "x"
    def formula(household, when):
        return household("housing_occupancy_status", when).decode()
class CodeText(Variable):
    value_type = str; entity = Household; definition_period = MONTH; label = "x"
    def formula(household, when):
        return household("housing_occupancy_status", when).astype(str)
def simulation(disk):
    sim = build_simulation(on_disk=disk, count=2)
    sim.tax_benefit_system.add_variable(Members); sim.tax_benefit_system.add_variable(CodeText)
    sim.set_input("housing_occupancy_status", "2026-01", np.array(["owner", "tenant"]))
    return sim
def dump(sim):
    simulation_dumper.dump_simulation(sim, tempfile.mkdtemp()); return "dumped"
sim = simulation(True); attempt("disk: calculate enum members", lambda: sim.calculate("Members", "2026-01")); attempt("disk: again", lambda: sim.calculate("Members", "2026-01")); attempt("disk: clone", lambda: sim.clone().calculate("Members", "2026-01"))
sim = simulation(False); attempt("memory: calculate enum members", lambda: sim.calculate("Members", "2026-01")); attempt("dump of enum members", lambda: dump(sim))
sim = simulation(False); sim.get_holder("salary").put_in_cache(np.ma.array([1.0, 2.0], mask=[False, True]), "2026-01"); attempt("dump of masked numbers", lambda: dump(sim))
sim = simulation(False); sim.persons.ids = strings; attempt("dump of StringDType ids", lambda: dump(sim))
sim = simulation(False); attempt("memory: text decoded", lambda: sim.calculate("CodeText", "2026-01", decode_enums=True))
