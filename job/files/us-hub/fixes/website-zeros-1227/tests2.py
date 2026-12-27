"""Step 4 in small batches: YAML or Python test files around has_input_for_period, on main as it is and with the shared repair ('all': every
variable; 'plain': only inputs without a formula). Prints each batch's changed cases at once, so a cut-off run still counts."""
import json, os, pathlib, re, resource, subprocess, sys, time
TREE, F = sys.argv[1], sys.argv[2]
sys.path.insert(0, F)
import patch
CORE = next(p for p in sys.path if "/runtime/core-" in p)
SHARD, SHARDS, PART = int(os.environ.get("SHARD", "0")), int(os.environ.get("SHARDS", "1")), os.environ.get("PART", "yaml")
BUDGET = float(os.environ.get("BUDGET", "6000")); T0 = time.time()
BASE = pathlib.Path(TREE) / "policyengine_us/tests/policy/baseline"
grep = lambda *a: subprocess.run(["grep", *a], capture_output=True, text=True).stdout.split()
users = [l.split("policyengine_us/")[-1] for l in grep("-rlF", "has_input_for_period", f"{TREE}/policyengine_us/variables")]
folders = set()
for u in users:
    rel = pathlib.Path(u).parent.relative_to("variables")
    while not (BASE / rel).is_dir():
        rel = rel.parent
    if len(rel.parts) >= 3:
        folders.add(BASE / rel)
stems = {pathlib.Path(u).stem for u in users}
if PART == "yaml":
    files = sorted({f for d in folders for f in d.rglob("*.yaml")} | {f for f in BASE.rglob("*.yaml") if f.stem in stems})
    size = 18
else:
    files = sorted(grep("-rlE", "has_input_for_period|" + "|".join(sorted(stems - {"county"})), f"{TREE}/policyengine_us/tests", "--include=*.py"))
    size = 3
mine = files[SHARD::SHARDS]
print(len(users), "files use it;", len(files), PART, "test files in", len(folders), "folders;", len(mine), "in this part", flush=True)
general = pathlib.Path(TREE) / "policyengine_us/tools/general.py"
clean = general.read_text()
cap = lambda: resource.setrlimit(resource.RLIMIT_AS, (11 * 2**30, 11 * 2**30))


def run(batch):
    head = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n"
    names = [str(f) for f in batch]
    body = f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
run_tests(CountryTaxBenefitSystem(), {names!r}, {{'verbose': False}})""" if PART == "yaml" else f"import pytest\npytest.main(['-q', '-p', 'no:cacheprovider', '--tb=line', '--rootdir={TREE}', *{names!r}])"
    try:
        done = subprocess.run([sys.executable, "-I", "-B", "-c", head + body], capture_output=True, text=True, preexec_fn=cap, timeout=1500)
        text = done.stdout + done.stderr
    except subprocess.TimeoutExpired as e:
        text = "TIMEOUT"
    lines = text.strip().splitlines() or ["(nothing printed)"]
    failed = {re.sub(r" - .*", "", l[7:]).split("baseline/")[-1].replace(TREE + "/", "") for l in lines if l.startswith("FAILED ")} | {l[:220].replace(TREE + "/", "") for l in lines if l.startswith("ERROR ")}
    summary = next((l for l in reversed(lines) if re.search(r"\d+ (passed|failed|error|skipped)", l)), None)
    return failed, summary or "NO SUMMARY: " + lines[-1][:160]


count = lambda s, w: sum(int(x) for x in re.findall(rf"(\d+) {w}", s))
tot = {h: dict(passed=0, failed=0, batches=0, broken=0) for h in ("none", "all", "plain")}
for i in range(0, len(mine), size):
    if time.time() - T0 > BUDGET:
        print("BUDGET reached; files left out:", len(mine) - i, flush=True); break
    got = {}
    for how in ("none", "all", "plain"):
        general.write_text(clean); patch.apply(TREE, "" if how == "none" else how)
        got[how] = run(mine[i:i + size])
        t = tot[how]; t["batches"] += 1; t["passed"] += count(got[how][1], "passed"); t["failed"] += count(got[how][1], "failed"); t["broken"] += got[how][1].startswith("NO SUMMARY")
    base = got["none"][0]
    for how in ("all", "plain"):
        for n in sorted(got[how][0] - base):
            print(f"NEWLY FAILS {how}: {n[:300]}", flush=True)
        for n in sorted(base - got[how][0]):
            print(f"NEWLY PASSES {how}: {n[:300]}", flush=True)
    for n in sorted(base):
        print(f"FAILS ON MAIN: {n[:240]}", flush=True)
    print(f"batch {i // size + 1}: " + " | ".join(f"{h}: {s[1][:90]}" for h, s in got.items()) + f" | {time.time() - T0:.0f} s", flush=True)
general.write_text(clean)
print("STATS " + json.dumps({f"{h} {k}": v for h, t in tot.items() for k, v in t.items()}), flush=True)
