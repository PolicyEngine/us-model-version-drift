"""One process: check which checkout loaded, then do the parts named in PARTS. Resumable; LABEL names the checkout."""
import os, runpy, sys
S = "/w/us-hub/fixes/deeming-speed-1221/ws/out/scripts"
sys.path.insert(0, S)
import policyengine_us
import lib, stamp
folder, label = policyengine_us.__file__, os.environ["LABEL"]
new = ["co_resident_parent_1_index", "co_resident_parent_2_index", "ssi_co_resident_spouse_index", "is_ssi_married",
       "is_ssi_married_and_co_resident", "ssi_student_earned_income", "ssi_ineligible_spouse_student_earned_income"]
found = [name in lib.system().variables for name in new]
assert ("deeming-speed-1221-base" in folder) == (label == "base"), folder
assert all(found) if label != "base" else not any(found), found
print(label, folder, "variables", len(lib.system().variables), flush=True)
for part in os.environ.get("PARTS", "record,measure,depth").split(","):
    if part == "record":
        stamp.check(f"values-{label}.pkl")
        import record
        record.main()
    elif part == "measure":
        stamp.check(f"measured-{label}.txt")
        runpy.run_path(f"{S}/measure_light.py", run_name="measure")
        stamp.check(f"values-{label}.pkl")
        import record
        record.main()
    elif part == "count":  # The case that CASES names, with every function counted.
        stamp.check(os.environ.get("COUNTS_NAME", "measured") + f"-{label}.txt")
        runpy.run_path(f"{S}/measure_light.py", run_name="measure")
    elif part == "trace":  # Python's own count of allocated memory at its highest.
        import time, measure_cases
        case = os.environ["TRACE"]
        sit = measure_cases.small() if case == "small" else measure_cases.MEASURED[case]()
        start = time.process_time()
        peak = lib.peak(sit)
        line = f"{label} {case} {len(sit['people'])} people tracemalloc peak {peak/1e6:.1f} MB ({time.process_time()-start:.0f} s of CPU while tracing)"
        print(line, flush=True)
        open(f"{S}/../traced.txt", "a").write(line + "\n")
    elif part == "depth":
        runpy.run_path(f"{S}/depth.py", run_name="depth")
    elif part == "memory":
        import measure_cases
        peak = lib.peak(measure_cases.small())
        print(label, "small UT+VA", f"tracemalloc peak {peak/1e6:.1f} MB", flush=True)
    print("PART DONE", part, flush=True)
