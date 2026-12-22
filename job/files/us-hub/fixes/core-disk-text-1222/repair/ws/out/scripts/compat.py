"""Compare stored files between two copies of Core.

python compat.py <name> <directory> [<older name>]
Writes the same values with the Core on PYTHONPATH, and records what it reads
back. With an older name, also reads that copy's files and compares everything.
"""
import hashlib, json, os, sys, warnings
import numpy as np
import policyengine_core
from policyengine_core.country_template import CountryTaxBenefitSystem
from policyengine_core.data_storage import OnDiskStorage
from policyengine_core.enums import EnumArray
from policyengine_core.periods import period
from policyengine_core.simulations import SimulationBuilder
from policyengine_core.tools import simulation_dumper

name, root = sys.argv[1:3]
older = sys.argv[3] if len(sys.argv) > 3 else None
print(name, "imports", policyengine_core.__file__)
system = CountryTaxBenefitSystem()
Status = system.variables["housing_occupancy_status"].possible_values
codes = Status.encode(np.array(["owner", "homeless", "tenant"]))
VALUES = {
    "int64": np.array([1, -2, 2**60]), "int32": np.array([1, 2], "i4"), "uint8": np.array([0, 255], "u1"),
    "float32": np.array([0.1, np.nan, -0.0], "f4"), "float64": np.array([0.1, np.inf, -0.0]),
    "bool": np.array([True, False]), "date": np.array(["2026-01-01", "NaT"], "M8[D]"),
    "fixed text": np.array(["CA", "Québec", ""]), "bytes": np.array([b"CA", b"NY"]),
    "empty": np.array([], "f4"), "empty text": np.array([], "U3"), "scalar": np.array(3.5),
    "two-dim": np.arange(6.0).reshape(2, 3), "fortran": np.asfortranarray(np.arange(6.0).reshape(2, 3)),
    "big-endian": np.array([1, 2], ">i4"), "complex": np.array([1 + 2j]),
    "enum": codes, "enum int64": EnumArray(np.array([0, 3]), Status), "enum uint8": EnumArray(np.array([0, 3], "u1"), Status),
    "enum empty": Status.encode(np.array([], "U5")),
}
PERIODS = {"month": period("2026-01"), "compound": period("year:2026:2")}

def sign(array):
    enum = getattr(array, "possible_values", None)
    return [type(array).__name__, None if enum is None else [m.name for m in enum], array.dtype.str, list(array.shape),
            bool(array.flags.writeable), array.tobytes(order="A").hex()]

def files(directory):
    found = {}
    for folder, _, names in os.walk(directory):
        for file in names:
            path = os.path.join(folder, file)
            found[os.path.relpath(path, directory)] = hashlib.sha256(open(path, "rb").read()).hexdigest()
    return found

def restored(directory):
    """Each stored value, read by a new storage."""
    out = {}
    for value in VALUES:
        storage = OnDiskStorage(os.path.join(directory, "storage", value), preserve_storage_dir=True)
        storage.restore()
        for key, when in PERIODS.items():
            out[f"{value}/{key}"] = sign(storage.get(when))
    simulation = simulation_dumper.restore_simulation(os.path.join(directory, "dump"), system)
    for entity, population in simulation.populations.items():
        out[f"dump/{entity}/ids"] = sign(np.asarray(population.ids)); out[f"dump/{entity}/count"] = population.count
        for variable, holder in population._holders.items():
            for when in holder.get_known_periods():
                out[f"dump/{variable}/{when}"] = [holder.is_derived(when), sign(holder.get_array(when))]
    return out

mine = os.path.join(root, name)
own = {}
for value, array in VALUES.items():
    os.makedirs(os.path.join(mine, "storage", value))
    storage = OnDiskStorage(os.path.join(mine, "storage", value), preserve_storage_dir=True)
    for key, when in PERIODS.items():
        storage.put(array, when)
        own[f"{value}/{key}"] = sign(storage.get(when))
simulation = SimulationBuilder().build_default_simulation(system, count=3)
simulation.persons.ids = np.array(["a", "béa", ""])
simulation.set_input("housing_occupancy_status", "2026-01", np.array(["owner", "homeless", "tenant"]))
simulation.set_input("salary", "2026-01", np.array([1000.0, 0.1, 0]))
simulation.set_input("birth", "ETERNITY", np.array(["1980-01-01", "2000-02-29", "1950-12-31"], "M8[D]"))
for variable in ("income_tax", "housing_allowance", "age", "disposable_income"):
    simulation.calculate(variable, "2026-01")
simulation_dumper.dump_simulation(simulation, os.path.join(mine, "dump"))
record = {"own": own, "restored": restored(mine), "files": files(mine)}
pickled = os.path.join(root, name + "-text"); os.makedirs(pickled)
OnDiskStorage(pickled, preserve_storage_dir=True).put(np.array(["CA"], object), PERIODS["month"])
json.dump(record, open(mine + ".json", "w"))
print(name, len(record["files"]), "files,", len(record["restored"]), "values restored")
if older:
    before = json.load(open(os.path.join(root, older + ".json")))
    record = json.loads(json.dumps(record))
    theirs = json.loads(json.dumps(restored(os.path.join(root, older))))
    print("older files read the same by both:", theirs == before["restored"], len(theirs))
    print("same storage reads the same in both:", record["own"] == before["own"], len(record["own"]))
    print("both write identical files:", record["files"] == before["files"], len(record["files"]))
    storage = OnDiskStorage(os.path.join(root, older + "-text"), preserve_storage_dir=True); storage.restore()
    try: print("older text file:", storage.get(PERIODS["month"]))
    except ValueError as error: print("older text file still refused:", error)
