"""On a GitHub runner: the parts in jobs.tsv, one tree at a time. For each: fetch a base commit that is on GitHub, apply a local commit's patch, prove the tree, run its test files. A summary line for each."""
import concurrent.futures, os, pathlib, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-3.49.41" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
CORE50 = "/w/core-3.50.1"
subprocess.run(["uv", "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", CORE50, "policyengine-core==3.50.1"])
CORE54 = "/w/core-3.54.0"
if "3.54.0" in (F / "jobs.tsv").read_text():
    subprocess.run(["uv", "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", CORE54, "policyengine-core==3.54.0"])
HEALTH = ("source_conflicts", "parameter_yaml_keys", "reference_urls", "no_concatenated_reference_urls", "no_in_place_writes_to_cached_arrays", "known_dead_reference_urls", "uprating_placement")


def part(name, core):
    folder, tree, log = F / name, f"/w/last-{name}", pathlib.Path(f"/w/last-{name}.log")
    word = lambda n: (folder / n).read_text().split()[0]
    git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    full = (folder / "change.patch").exists()  # the others run only their households, at a commit that is on GitHub
    if full:
        git("apply", "--index", str(folder / "change.patch"))
        assert git("write-tree") == word("tree.txt"), "another tree"
        git("-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "state")
    files = [f for f in (folder / "tests.txt").read_text().split() if (pathlib.Path(tree) / f).exists()] if full else []
    if (folder / "probe.yaml").exists():
        shutil.copy(folder / "probe.yaml", f"{tree}/policyengine_us/tests/policy/probe.yaml")
        files.append("policyengine_us/tests/policy/probe.yaml")
    yaml = [f for f in files if not f.endswith(".py")]
    py = [f for f in files if f.endswith(".py")]
    py += [] if not full else [p for n in HEALTH for p in [f"policyengine_us/tests/code_health/test_{n}.py"] if (pathlib.Path(tree) / p).exists() and p not in py]
    started = time.time()

    def run(code):
        with open(log, "a") as out:
            return subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{core!r}, {tree!r}]\nos.chdir({tree!r})\n" + code], stdout=out, stderr=subprocess.STDOUT).returncode

    a = run(f"""import importlib.metadata, policyengine_us, policyengine_core
print("core", policyengine_core.__file__, "us", policyengine_us.__file__, flush=True)
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({tree!r}, p) for p in {yaml!r}], {{'verbose': False}}))""")
    b = py and run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={tree}', *{py!r}]))")
    rules = "not run"
    if full and name != "rel" and not (pathlib.Path(tree) / "rules/registry.toml").exists():
        rules = "this tree has no rules/registry.toml"
    elif full and name != "rel":  # core's formula check, as main's workflow runs it, with the core version of main's lock file
        env = {k: v for k, v in os.environ.items() if not k.startswith(("UV_", "PYTHON"))}
        c = subprocess.run(["uvx", "--from", "policyengine-core==3.54.0", "policyengine-core", "check-formulas", "--base-ref", word("base")], cwd=tree, env=env, capture_output=True, text=True)
        rules = ("passed" if not c.returncode else f"rc {c.returncode}") + " | " + " / ".join((c.stdout + c.stderr).strip().splitlines()[-40:])[:6000]
    lines = log.read_text(errors="replace").splitlines()
    shown = [x[:400] for x in lines if x.startswith(("core ", "FAILED", "ERROR", "E  ")) or " passed" in x or " failed" in x or "Error" in x]
    return "\n".join([f"##### {name}: commit {word('head')}, tree proved, {len(yaml)} YAML files or folders, {len(py)} Python files, {time.time() - started:.0f} s", *shown[:60], f"SUMMARY {name}: YAML {'FAILED' if a else 'passed'} | Python {'FAILED' if b else 'passed' if py else 'none'}", f"FORMULA CHECK {name} (core 3.54.0, base {word('base')[:10]}): {rules}"]), a or b


jobs = [line.split() for line in (F / "jobs.tsv").read_text().splitlines()]  # name, core, stage
jobs = [(name, {"3.50.1": CORE50, "3.54.0": CORE54}.get(core, CORE), stage) for name, core, stage in jobs]
bad = 0
for stage in sorted({j[2] for j in jobs}):  # two trees at once need more than 14 GB
    with concurrent.futures.ThreadPoolExecutor(1) as pool:
        for done in concurrent.futures.as_completed([pool.submit(part, *j[:2]) for j in jobs if j[2] == stage]):
            try:
                text, failed = done.result()
            except Exception as error:
                text, failed = f"a part stopped: {error!r}", 1
            print(text, flush=True)
            bad |= bool(failed)
print("ALL", "FAILED" if bad else "passed", len(jobs), "parts")
sys.exit(int(bad))
