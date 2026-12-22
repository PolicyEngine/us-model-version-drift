"""Compare what ck_probe.py kept from the two checkouts, byte for byte."""
import collections, os, pickle, sys
import numpy as np
OUT, GROUP = "/w/us-hub/fixes/deeming-speed-1221/ws/out/check", os.environ.get("CK_GROUP", "")
old, new = (pickle.load(open(f"{OUT}/ck-values-{label}{GROUP}.pkl", "rb")) for label in ("base", "new"))
print("cases", len(old), len(new), "in one only", sorted(old.keys() ^ new.keys()))
arrays = values = stored = people = errors = 0
bad, only, nonzero = collections.defaultdict(list), collections.Counter(), collections.Counter()
for case in old.keys() & new.keys():
    a, b = old[case], new[case]
    if "failed" in a or "failed" in b:
        print("FAILED", case, a.get("failed"), "|", b.get("failed"))
        continue
    people += a["people"]
    if a["errors"] != b["errors"]:
        print("ERRORS DIFFER", case, {k: (a["errors"].get(k), b["errors"].get(k)) for k in a["errors"].keys() ^ b["errors"].keys()} or "same names, other text")
    errors += len(a["errors"])
    for name in a["values"].keys() & b["values"].keys():
        x, y = a["values"][name], b["values"][name]
        arrays, values = arrays + 1, values + x.size
        same = (x.dtype == y.dtype and x.shape == y.shape and (list(map(str, x)) == list(map(str, y)) if x.dtype == object else x.tobytes() == y.tobytes()))
        if not same:
            rows = np.flatnonzero(np.array([str(p) != str(q) for p, q in zip(x, y)]))
            size = float(np.max(np.abs(x[rows].astype(float) - y[rows].astype(float)))) if x.dtype.kind in "fbi" and rows.size else None
            bad[case].append((name, int(rows.size), size, [str(v) for v in x[rows][:3]], [str(v) for v in y[rows][:3]]))
        if x.dtype.kind in "fbi":
            nonzero[name] += int(np.count_nonzero(x))
    for key in a["stored"].keys() | b["stored"].keys():
        if key not in a["stored"] or key not in b["stored"]:
            only[("before only" if key in a["stored"] else "after only", key[0])] += 1
        else:
            stored += 1
            if a["stored"][key] != b["stored"][key]:
                bad[case].append(("stored " + " ".join(key), None, None, None, None))
print("people", people, "output arrays", arrays, "values", values, "stored arrays", stored, "calls that raised on both", errors)
print("CASES WITH A DIFFERENCE", len(bad))
for case, items in bad.items():
    shown = [i for i in items if not i[0].startswith("stored")]
    print("==", case, len(shown), "outputs and", len(items) - len(shown), "stored arrays differ")
    for item in sorted(shown, key=lambda i: -(i[2] or 0))[:14]:
        print("    ", item)
    names = collections.Counter(i[0].split()[1] for i in items if i[0].startswith("stored"))
    print("     stored:", names.most_common(14))
print("stored in one checkout only", dict(only))
for name in ("ssi", "ssi_unearned_income_deemed_from_ineligible_parent", "ssi_earned_income_deemed_from_ineligible_spouse", "ssi_unearned_income_deemed_from_ineligible_spouse", "ssi_spousal_deeming_child_allocations", "ssi_blind_or_disabled_working_student_exclusion",
             "medicaid_optional_senior_or_disabled_unearned_income_deemed_from_ineligible_parent", "ks_sspp_eligible", "ut_dhhs_ssp_eligible", "in_ssp_rcap_eligible", "in_ssp_sapn_eligible", "oh_rss_eligible", "ks_sspp", "ut_dhhs_ssp", "in_ssp", "oh_rss", "household_state_benefits"):
    print("   true or nonzero", name, nonzero[name])
