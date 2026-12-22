"""The situations perf.py times. Batches are random made-up households, drawn like record.py's, in state order."""
import os, sys
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/scripts")
os.environ.setdefault("LABEL", "none")
import numpy as np
import lib
import measure_cases as cases
import record

# Nobody in these batches is in a facility, as in a dataset that leaves those inputs unset.
FACILITY = ("ssi_lives_in_medical_treatment_facility", "ssi_medicaid_pays_majority_of_care", "receives_ssi")


def batch(seed, states, households):
    rng = np.random.default_rng(seed)
    made = []
    for i in range(households):
        state, people = record.household(rng, 2027, states[i * len(states) // households], set())
        for person in people:
            for name in FACILITY:
                person["inputs"].pop(name, None)
        made.append((state, people))
    return lib.situation(made)


def candidate():
    """UT + VA with one aged Utah resident of a facility, for whom the supplement does need Medicaid."""
    person = lib.p(70, ssi_lives_in_medical_treatment_facility=True, ssi_medicaid_pays_majority_of_care=True)
    return lib.situation([("UT", [person])] + [(s, f()) for s in ("UT", "VA") for f in lib.TYPES.values()])


PERF = {
    "batch UT-VT-VA-WA-WV": lambda: batch(12750, ["UT", "VT", "VA", "WA", "WV"], 500),
    "batch SC-SD-TN-TX": lambda: batch(12751, ["SC", "SD", "TN", "TX"], 500),
    "UT+VA": cases.MEASURED["UT+VA"],
    "MO+UT+VA": cases.MEASURED["MO+UT+VA"],
    "UT+VAx30": cases.MEASURED["UT+VAx30"],
    "CO+VA": cases.MEASURED["CO+VA"],
    "six": cases.MEASURED["six"],
    "MO+CO+VA": cases.MEASURED["MO+CO+VA"],
    "UT+VA with a candidate": candidate,
    "full batch UT-VT-VA-WA-WV": lambda: batch(12752, ["UT", "VT", "VA", "WA", "WV"], 2_500),
}
