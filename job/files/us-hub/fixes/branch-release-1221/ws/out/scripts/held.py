"""Every numpy array a simulation object can reach without leaving it."""

import numpy as np
from policyengine_core.simulations import Simulation

# Shared with, or leading to, other simulations.
SKIP = {
    "tax_benefit_system",
    "parent_branch",
    "branches",
    "tracer",
    "_current_law",
    "_supplied_current_law",
    "dataset",
    "simulation",
    "entity",
    "variable",
    "population",
}


def arrays_held(simulation):
    found, seen, waiting = [], set(), [(k, v) for k, v in vars(simulation).items()]
    while waiting:
        key, value = waiting.pop()
        if isinstance(key, str) and key in SKIP:
            continue
        if isinstance(value, np.ndarray):
            found.append(value)
            continue
        if id(value) in seen or isinstance(value, (str, bytes, int, float, type, Simulation)):
            continue
        seen.add(id(value))
        if isinstance(value, dict):
            waiting += [(None if not isinstance(k, str) else "", v) for k, v in value.items()]
            waiting += [("", k) for k in value if not isinstance(k, str)]
        elif isinstance(value, (list, tuple, set, frozenset)):
            waiting += [("", v) for v in value]
        elif type(value).__module__.startswith("policyengine"):
            waiting += list(getattr(value, "__dict__", {}).items())
    return found


def buffers(arrays):
    owned = {}
    for array in arrays:
        while isinstance(array.base, np.ndarray):
            array = array.base
        owned[id(array)] = array.nbytes
    return owned
