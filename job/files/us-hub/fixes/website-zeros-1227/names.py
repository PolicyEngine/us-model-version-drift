"""For the named YAML files: run every case alone, on main as it is and with the repair, and print the cases that change, by name and with the message."""
import os, pathlib, subprocess, sys, re
TREE, F = sys.argv[1], sys.argv[2]
sys.path.insert(0, F)
import patch
CORE = next(p for p in sys.path if "/runtime/core-" in p)
BASE = pathlib.Path(TREE) / "policyengine_us/tests/policy/baseline"
general = pathlib.Path(TREE) / "policyengine_us/tools/general.py"; clean = general.read_text()
for f in os.environ["ONLYFILES"].split(",")[int(os.environ.get("SHARD", "0"))::int(os.environ.get("SHARDS", "1"))]:
    for how in ("all", "plain"):
        general.write_text(clean); patch.apply(TREE, "" if how == "none" else how)
        done = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nrun_tests(CountryTaxBenefitSystem(), [{str(BASE / f)!r}], {{'verbose': False}})"], capture_output=True, text=True)
        lines = (done.stdout + done.stderr).splitlines()
        keep = [l for l in lines if re.search(r"^E |^FAILED|_{5,}|passed|failed", l)]
        print(f"#### {f} {how}", *[l[:300] for l in keep[:90]], sep="\n  ", flush=True)
general.write_text(clean)
