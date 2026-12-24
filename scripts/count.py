"""Counts of immigration statuses in a Microcosm file. Counts only; no person rows."""
import sys, collections, h5py, numpy as np
f = h5py.File(sys.argv[1], "r"); hits = []
def show(name, o):
    if isinstance(o, h5py.Dataset):
        if "immigration" in name.lower(): hits.append((name, None))
        for c in (o.dtype.names or ()):
            if "immigration" in c.lower(): hits.append((name, c))
f.visititems(show); print("columns:", hits)
assert hits, "no immigration column"
for name, c in hits:
    v = f[name]; print("==", name, c, v.shape, v.dtype if c is None else v.dtype[c])
    x = v[c] if c else v[()]
    x = np.asarray(x).ravel()
    print(collections.Counter(i.decode() if isinstance(i, bytes) else str(i) for i in x.tolist()).most_common(30))
