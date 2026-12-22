"""Run every SNAP test file and the listed files of programs that use SNAP, one at a time, on the final code. SHARD=k/n runs every n-th file."""
import contextlib, gc, glob, io, json, os, re, time
import policyengine_core
import policyengine_us
from policyengine_us import CountryTaxBenefitSystem
from policyengine_core.tools import test_runner
from policyengine_core.tools.test_runner import run_tests

t0 = time.time()
repo = os.path.dirname(os.path.dirname(policyengine_us.__file__))
ws = os.path.dirname(repo)
k, n = map(int, os.environ.get("SHARD", "0/1").split("/"))
core = re.search(r"core-([\d.]+)", policyengine_core.__file__)[1]
snap = [os.path.relpath(f, repo) for f in glob.glob(f"{repo}/policyengine_us/tests/policy/baseline/gov/usda/snap/**/*.yaml", recursive=True)]
other = open(f"{ws}/out/other_list.txt").read().split()
other = [f for f in other if f.endswith(".yaml")]
files = sorted(set(snap) | set(other))
missing = [f for f in files if not os.path.exists(f"{repo}/{f}")]
print("core", core, len(snap), "SNAP files,", len(files) - len(snap), "others; missing:", missing, flush=True)
system = CountryTaxBenefitSystem()
with open(f"{ws}/out/final_files_{k}.jsonl", "w") as record:
    for f in files[k::n]:
        test_runner._tax_benefit_system_cache.clear()
        gc.collect()
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            rc = int(run_tests(system, [f"{repo}/{f}"], {"verbose": False}))
        text = out.getvalue()
        last = text.strip().splitlines()[-1].strip("= ")
        count = lambda word: int((re.search(rf"(\d+) {word}", last) or [0, 0])[1])
        row = {"file": f, "core": core, "rc": rc, "passed": count("passed"), "failed": count("failed") + count("error"), "fails": re.findall(r"Test '(.+?)':\n\s+(.+)", text)}
        record.write(json.dumps(row) + "\n")
        record.flush()
        if rc:
            print(rc, last, f, row["fails"][:3], text[-1500:] if not row["fails"] else "", flush=True)
rows = [json.loads(line) for line in open(f"{ws}/out/final_files_{k}.jsonl")]
print(f"DONE {len(rows)} files, {sum(r['passed'] for r in rows)} passed, {sum(r['failed'] for r in rows)} failed, {time.time() - t0:.0f}s")
