"""Which cases change with the repair, by name: every case of the named YAML files goes into a file of its own, so a failure points at one case."""
import os, pathlib, re, subprocess, sys, yaml
TREE, F = sys.argv[1], sys.argv[2]
sys.path.insert(0, F)
import patch
CORE = next(p for p in sys.path if "/runtime/core-" in p)
BASE = pathlib.Path(TREE) / "policyengine_us/tests/policy/baseline"
general = pathlib.Path(TREE) / "policyengine_us/tools/general.py"; clean = general.read_text()
out = pathlib.Path("/w/one-case"); out.mkdir(exist_ok=True)
names = {}
for f in os.environ["ONLYFILES"].split(","):
    cases = yaml.safe_load((BASE / f).read_text())
    for i, case in enumerate(cases if isinstance(cases, list) else [cases]):
        key = f"case_{len(names):05d}"
        names[key] = (f, i + 1, str(case.get("name")))
        (out / f"{key}.yaml").write_text(yaml.safe_dump([case], sort_keys=False, allow_unicode=True))
print("cases", len(names), flush=True)
base = None
for how in ("none", "all", "plain"):
    general.write_text(clean); patch.apply(TREE, "" if how == "none" else how)
    done = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nrun_tests(CountryTaxBenefitSystem(), [{str(out)!r}], {{'verbose': False}})"], capture_output=True, text=True)
    text = done.stdout + done.stderr
    failed = sorted({m for l in text.splitlines() if l.startswith(("FAILED", "ERROR")) for m in re.findall(r"case_\d{5}", l)})
    print(f"#### {how}: {len(failed)} fail; {text.strip().splitlines()[-1][:120]}", flush=True)
    base = failed if base is None else base
    for k in failed:
        if how == "none" or k not in base:
            print(f"CHANGED {how} | {names[k][0]} | {names[k][1]} | {names[k][2][:220]}", flush=True)
general.write_text(clean)
