"""Look at the national file: format, sizes, households per state. With a factor above 1, repeat households with new ids. Counts only."""
import hashlib, json, pathlib, re, shutil, sys

import h5py
import numpy as np
import pandas as pd

source, target, factor = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), float(sys.argv[3])
ENTITIES = ("person", "household", "tax_unit", "spm_unit", "family", "marital_unit")
ID = re.compile(r"(?:^|_)(person|household|tax_unit|spm_unit|family|marital_unit)_id$")


def owner(column):
    found = ID.search(column)
    return found.group(1) if found and "source" not in column else None


with h5py.File(source, "r") as store:
    top = {name: (type(node).__name__, len(node) if isinstance(node, h5py.Group) else node.shape) for name, node in store.items()}
print("FORMAT", len(top), "top nodes, first:", {k: str(v) for k, v in list(top.items())[:9]}, flush=True)
tables = set(ENTITIES) <= set(top) and all(isinstance(h5py.File(source, "r")[e], h5py.Group) and "pandas_type" in h5py.File(source, "r")[e].attrs for e in ENTITIES)
print("entity tables" if tables else "arrays by variable and period", flush=True)
if tables:
    with pd.HDFStore(source, mode="r") as store:
        frames = {entity: store[entity] for entity in ENTITIES}
        kinds = {entity: store.get_storer(entity).format_type for entity in ENTITIES}
    print("kinds", kinds, flush=True)
    household = frames["household"]
    state, ids = household["state_fips"].to_numpy(), household["household_id"].to_numpy()
    person_household = frames["person"]["person_household_id" if "person_household_id" in frames["person"] else "household_id"].to_numpy()
else:
    with h5py.File(source, "r") as store:
        period = sorted(store["household_id"])[0] if isinstance(store["household_id"], h5py.Group) else None
        read = lambda name: store[name][period][...] if period else store[name][...]
        state, ids, person_household = read("state_fips"), read("household_id"), read("person_household_id")
sizes = {}
state_of = pd.Series(state, index=ids)
persons = state_of.reindex(person_household).value_counts()
for fips, count in pd.Series(state).value_counts().items():
    sizes[int(fips)] = [int(count), int(persons.get(fips, 0))]
if factor > 1:
    keep = np.zeros(len(ids), bool)
    for fips in np.unique(state):
        where = np.flatnonzero(state == fips)
        # evenly spread over the state's records, so a repeated part looks like the whole
        keep[where[np.unique(np.linspace(0, len(where) - 1, round((factor - 1) * len(where))).astype(int))]] = True
    chosen = set(ids[keep].tolist())
    people = np.fromiter((h in chosen for h in person_household.tolist()), bool, len(person_household))
    assert tables, "only entity tables are repeated here"
    person = frames["person"]
    link = lambda entity: next(c for c in (f"person_{entity}_id", f"{entity}_id") if c in person)
    pick = {"person": people, "household": keep}
    for entity in ENTITIES[2:]:
        pick[entity] = frames[entity][f"{entity}_id"].isin(person.loc[people, link(entity)]).to_numpy()
    offset = {entity: int(frames[entity][f"{entity}_id"].max()) + 1 for entity in ENTITIES}
    big = {}
    for entity in ENTITIES:
        frame, extra = frames[entity], frames[entity][pick[entity]].copy()
        for column in frame.columns:
            of = owner(column)
            if of and np.issubdtype(frame[column].dtype, np.number):
                values = extra[column].to_numpy()
                new = values.astype(np.float64) + offset[of]
                info = np.iinfo(values.dtype) if np.issubdtype(values.dtype, np.integer) else None
                assert info is None or new.max() <= info.max, f"{column} would not fit {values.dtype}"
                extra[column] = (values + np.asarray(offset[of], values.dtype)).astype(values.dtype)
        big[entity] = pd.concat([frame, extra], ignore_index=True)
        assert big[entity][f"{entity}_id"].is_unique and (big[entity].dtypes == frame.dtypes).all(), entity
    shutil.copy(source, target)
    with pd.HDFStore(target, mode="a") as store:
        for entity in ENTITIES:
            store.remove(entity)
            store.put(entity, big[entity], format=kinds[entity])
    household = big["household"]
    person = big["person"]
    state_of = pd.Series(household["state_fips"].to_numpy(), index=household["household_id"].to_numpy())
    persons = state_of.reindex(person[link("household")].to_numpy()).value_counts()
    sizes = {int(f): [int(c), int(persons.get(f, 0))] for f, c in household["state_fips"].value_counts().items()}
elif source != target:
    shutil.copy(source, target)
digest = hashlib.sha256()
with open(target, "rb") as handle:
    for block in iter(lambda: handle.read(1 << 22), b""):
        digest.update(block)
if tables:
    print("columns", {entity: frames[entity].shape[1] for entity in ENTITIES}, "rows", {entity: len((big if factor > 1 else frames)[entity]) for entity in ENTITIES}, flush=True)
pathlib.Path(sys.argv[4]).write_text(json.dumps({"sha256": digest.hexdigest(), "states": sizes, "bytes": target.stat().st_size}))
print("households", sum(v[0] for v in sizes.values()), "persons", sum(v[1] for v in sizes.values()), "MB", target.stat().st_size // 10**6, flush=True)
