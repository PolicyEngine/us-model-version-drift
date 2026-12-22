"""Read and write unusual arrays through Core's disk storage and print what happens."""
import copy, os, pickle, sys, tempfile, warnings
import numpy as np
import policyengine_core
from policyengine_core.country_template.entities import Household
from policyengine_core.country_template.variables.housing import HousingOccupancyStatus as Status
from policyengine_core.data_storage import OnDiskStorage
from policyengine_core.enums import EnumArray
from policyengine_core.periods import MONTH, period
from policyengine_core.tools import simulation_dumper
from policyengine_core.variables import Variable
from tests.fixtures.disk_storage import build_simulation
warnings.simplefilter("ignore")
print("core", policyengine_core.__file__, "numpy", np.__version__)
P = period("2026")
codes = Status.encode(np.array(["owner", "tenant"]))

def show(value):
    if isinstance(value, np.ndarray):
        return f"{type(value).__name__} {value.dtype} {value.shape} {np.asarray(value).tolist()!r} writeable={value.flags.writeable} enum={getattr(value, 'possible_values', None) is not None}"
    return repr(value)

def attempt(name, action):
    try:
        print(f"{name}: {show(action())}")
    except Exception as error:
        print(f"{name}: {type(error).__name__}: {str(error)[:150]}")

def new():
    return OnDiskStorage(tempfile.mkdtemp(), preserve_storage_dir=True)

def round_trip(value):
    s = new(); s.put(value, P); return s.get(P)

print("-- text made from an enum")
text = codes.astype(str)
attempt("in memory", lambda: text)
for name, value in {"object": text.astype(object), "fixed": text, "bytes": codes.astype("S"), "empty": codes[:0].astype(str).astype(object), "2-d": codes.reshape(2, 1).astype(str).astype(object), "0-d": np.asarray(text.astype(object)[0]).view(EnumArray)}.items():
    attempt(name, lambda: round_trip(value))
attempt("enum codes", lambda: round_trip(codes))
attempt("enum codes, int64", lambda: round_trip(codes.astype("i8")))
attempt("enum 0 rows", lambda: round_trip(codes[:0]))
attempt("enum members", lambda: round_trip(codes.decode()))
attempt("np.isin on an enum", lambda: np.isin(codes, [0]))
attempt("np.equal on an enum", lambda: np.equal(codes, 0))
attempt("codes.astype(bool)", lambda: codes.astype(bool))

print("-- copies of a storage that holds an enum and text")
s = new(); s.put(codes, P); s.put(text.astype(object), period("2027"))
for name, other in {"clone": s.clone(), "copy": copy.copy(s), "deepcopy": copy.deepcopy(s), "pickle": pickle.loads(pickle.dumps(s))}.items():
    attempt(name + " enum", lambda: other.get(P)); attempt(name + " text", lambda: other.get(period("2027")))
c = s.clone(); c.put(text.astype(object), P); c.put(codes, period("2027"))
attempt("source keeps its enum", lambda: s.get(P)); attempt("source keeps its text", lambda: s.get(period("2027")))
attempt("clone has text", lambda: c.get(P)); attempt("clone has enum", lambda: c.get(period("2027")))
s = new(); s.put(codes, P); s.put(text.astype(object), P); attempt("same storage, text over enum", lambda: s.get(P))
s.put(codes, P); attempt("same storage, enum over text", lambda: s.get(P))
s = new(); s.make_read_only(); s.put(text.astype(object), P); attempt("read-only text", lambda: s.get(P))

print("-- arrays it can't store, each written over a good value")
fields = np.array([("a", 1)], dtype=[("name", object), ("n", int)])
for name, value in {"StringDType": np.array(["CA", "NY"], dtype=np.dtypes.StringDType()), "structured with objects": fields, "mask, nothing hidden": np.ma.array([1, 2]), "dict": np.array([{}], dtype=object), "date object": np.array([np.datetime64("2026-01-01")], dtype=object)}.items():
    s = new(); s.put(np.array([1.0, 2.0]), P)
    attempt(name + " put", lambda: s.put(value, P)); attempt(name + " then get", lambda: s.get(P))

print("-- values")
big = np.array([2**80, -0.0, np.inf, -np.inf, np.nan, "\ud800", "a\x00", "\x00", True, 0, 1.0, np.float32(0.1), np.bool_(True), np.uint64(2**64 - 1), np.longdouble("0.1"), None], dtype=object)
got = round_trip(big)
print([(type(x).__name__, repr(x)) for x in got]); print(np.signbit(got[1]), got[14] == big[14])
attempt("surrogate pair", lambda: round_trip(np.array(["\ud83d\ude00"], dtype=object)))
attempt("numpy text with NUL inside and at end", lambda: round_trip(np.array([np.str_("a\x00b\x00")], dtype=object)))
attempt("shape (0, 3)", lambda: round_trip(np.empty((0, 3), dtype=object)))
attempt("nested list item", lambda: round_trip(np.array([None, "x", None], dtype=object)))

print("-- a simulation")
class CodeText(Variable):
    value_type = str; entity = Household; definition_period = MONTH; label = "x"
    def formula(household, when):
        return household("housing_occupancy_status", when).astype(str)
class IsOwner(Variable):
    value_type = bool; entity = Household; definition_period = MONTH; label = "x"
    def formula(household, when):
        return household("housing_occupancy_status", when).astype(bool)
for disk in (True, False):
    sim = build_simulation(on_disk=disk, count=2)
    sim.tax_benefit_system.add_variable(CodeText); sim.tax_benefit_system.add_variable(IsOwner)
    sim.set_input("housing_occupancy_status", "2026-01", np.array(["owner", "tenant"]))
    print("on disk", disk)
    for name in ("CodeText", "IsOwner", "housing_occupancy_status"):
        attempt(name + " first", lambda: sim.calculate(name, "2026-01"))
        attempt(name + " again", lambda: sim.calculate(name, "2026-01"))
        attempt(name + " decoded", lambda: sim.calculate(name, "2026-01", decode_enums=True))
        attempt(name + " clone", lambda: sim.clone().calculate(name, "2026-01"))
        attempt(name + " nested branch", lambda: sim.get_branch("a").get_branch("b").calculate(name, "2026-01"))
    where = tempfile.mkdtemp()
    simulation_dumper.dump_simulation(sim, where)
    back = simulation_dumper.restore_simulation(where, sim.tax_benefit_system)
    for name in ("CodeText", "IsOwner", "housing_occupancy_status"):
        attempt(name + " restored", lambda: back.get_holder(name).get_array(period("2026-01")))
