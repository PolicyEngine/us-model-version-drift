"""On the main simulation: what stays stored when an input changes after a first calculation, and is what follows right?"""
import json, os, sys
os.environ["CK_ONLY"] = "nothing"
os.environ["CK_GROUP"] = "-after"
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/check/scripts")
import numpy as np
from ck_leads import CHANGES, FAMILIES, LABEL, OUT, simulate

FIRST = [("ssi", "2027-01"), ("household_net_income", 2027), ("is_ssi_ineligible_spouse", 2027), ("ssi_spousal_deeming_child_allocations", "2027-01"), ("is_ssi_ineligible_parent", 2027),
         ("ga_tanf_is_child", "2027-01"), ("snap", "2027-01"), ("medicaid", 2027), ("eitc", 2027), ("is_ssi_ineligible_child", 2027), ("wi_works_custodial_parent", "2027-01"), ("age", 2027)]
THEN = [("ssi", "2027-02"), ("ssi", 2027), ("is_ssi_ineligible_parent", 2027), ("ssi_unearned_income_deemed_from_ineligible_parent", 2027), ("medicaid", 2027), ("ga_tanf_is_child", "2027-02")]


def stored(sim):
    keys = getattr(sim, "_user_input_keys", set())
    return {(name, str(p)) for population in sim.populations.values() for name, holder in population._holders.items() for p in holder.get_known_periods() if (name, sim.branch_name, p) not in keys}


out = {}
for label in ("parent ids", "spouses", "student", "wages", "support paid"):
    situation = FAMILIES()
    changes = CHANGES[label](len(situation["people"]))
    fresh = simulate(situation)
    for change in changes:
        fresh.set_input(*change)
    want = {then: np.array(fresh.calculate(*then)) for then in THEN}
    for first in FIRST:
        sim = simulate(situation)
        sim.calculate(*first)
        before = stored(sim)
        ever = getattr(sim, "_ltss_ever_computed", None)
        for change in changes:
            sim.set_input(*change)
        after = stored(sim)
        wrong = [f"{then[0]} {then[1]}" for then in THEN if not np.array_equal(np.array(sim.calculate(*then)), want[then])]
        out[f"{label} after {first[0]}"] = wrong
        print(LABEL, label, "| after", *first, "| long-term care", ever, "| stored", len(before), "then", len(after), "| rows kept", sorted(n for n, _ in after if n in ("co_resident_parent_1_index", "ssi_co_resident_spouse_index", "is_ssi_married")), "| wrong", wrong, flush=True)
json.dump(out, open(f"{OUT}/ck-after-{LABEL}.json", "w"), indent=1)
print("AFTER DONE", LABEL)
