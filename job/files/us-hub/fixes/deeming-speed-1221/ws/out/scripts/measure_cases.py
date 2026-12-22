import sys
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/scripts")
import lib


def caretaker():
    return [lib.p(58, employment_income=6_000, mo_tanf_is_non_parent_caretaker=True), lib.p(9, parents=(-1,))]


def build(states, mo=False):
    return lib.situation(([("MO", caretaker())] if mo else []) + [(s, f()) for s in states for f in lib.TYPES.values()])


# The slowest case goes first: peak resident memory only rises, so only a run's first case has its own.
MEASURED = {
    "MO+UT+VA": lambda: build(["UT", "VA"], mo=True),
    "UT+VA": lambda: build(["UT", "VA"]),
    "CO+VA": lambda: build(["CO", "VA"]),
    "MO+CO+VA": lambda: build(["CO", "VA"], mo=True),
    "six": lambda: build(["CO", "IN", "KS", "OH", "UT", "VA"]),
    "MO+UT": lambda: build(["UT"], mo=True),
    "MO+CO": lambda: build(["CO"], mo=True),
    "UT+VAx30": lambda: lib.situation([(s, f()) for _ in range(30) for s in ("UT", "VA") for f in lib.TYPES.values()]),
}


def small():
    """One household with a blind child in each of Utah and Virginia, small enough to trace every allocation."""
    return lib.situation([(state, lib.disabled_child()) for state in ("UT", "VA")])
