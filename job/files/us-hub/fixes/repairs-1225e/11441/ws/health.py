"""Run the repository's code health tests that read parameters, references and variables, one process for each file."""
import pathlib, subprocess, sys

REPO = pathlib.Path(__file__).resolve().parent / "repo"
NAMES = ["test_parameter_yaml_keys", "test_parameter_folder_labels", "test_reference_urls", "test_no_concatenated_reference_urls", "test_known_dead_reference_urls",
         "test_source_conflicts", "test_uprating_placement", "test_monthly_boolean_add", "test_no_in_place_writes_to_cached_arrays",
         "test_no_builtin_sum_over_entity_calls", "test_no_engine_time_randomness", "test_core_public_equivalents"]
bad = 0
for name in NAMES:
    code = (f"import sys,pytest; sys.path[:0]={sys.path[:2]!r}; "
            f"sys.exit(pytest.main(['-q','-p','no:cacheprovider','--rootdir={REPO}','{REPO}/policyengine_us/tests/code_health/{name}.py']))")
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code], cwd=REPO, capture_output=True, text=True)
    tail = done.stdout.strip().splitlines()[-1:] or [done.stderr[-400:]]
    print(name, "rc", done.returncode, tail[0], flush=True)
    if done.returncode:
        bad += 1
        print(done.stdout[-2500:], flush=True)
sys.exit(1 if bad else 0)
