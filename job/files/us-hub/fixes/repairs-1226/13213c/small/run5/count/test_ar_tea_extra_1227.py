"""Only for a test run: main's formula check with policyengine-core 3.54.0, and the description's households and the new cases on main."""
import os, pathlib, re, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent; TREE = "/w/change-tree"; CORE = next(p for p in sys.path if "/runtime/core-" in p)
MAIN = "8aa0d397bde83a57b9c74fafeb4eab9cdb8e19ad"


def run_yaml(tree, files):
    code = f"import os, sys\nsys.path[:0] = {[CORE, tree]!r}\nos.chdir({tree!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), {files!r}, {{'verbose': False}}))"
    return subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True).stdout


def test_on_main(capsys):
    def say(*a):
        with capsys.disabled(): print("EXTRA", *a, flush=True)
    tea = TREE + "/policyengine_us/tests/policy/baseline/gov/states/ar/dhs/tea/"
    with tempfile.TemporaryDirectory() as tmp:
        main = f"{tmp}/main-tree"; git = lambda *a: subprocess.run(["git", "-C", main, *a], check=True, capture_output=True)
        subprocess.run(["git", "init", "-q", main], check=True); git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", MAIN); git("checkout", "-q", "FETCH_HEAD")
        rows = pathlib.Path(tmp) / "rows.yaml"; rows.write_text((HERE / "probe_rows.yaml").read_text())
        for name, tree in (("main", main), ("here", TREE)):
            text = run_yaml(tree, [str(rows)] + ([tea + f for f in ("ar_tea_parent_relationships.yaml", "ar_tea_snap.yaml", "ar_tea_immigration_status_eligible.yaml")] if name == "main" else []))
            say(f"== {name}")
            for line in text.splitlines():
                if re.search(r"^  Test '|differs from|^/|passed|failed|Error|error", line): say("  ", name, line.strip()[:330])


def test_formulas(capsys):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("UV_", "PYTHON"))}
    git = lambda *a: subprocess.run(["git", "-C", TREE, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
    base = git("rev-parse", "HEAD"); git("commit", "-q", "--no-verify", "-m", "the change"); bad = 0
    try:
        for command in (["check-formulas"], ["rules", "guard"]):
            c = subprocess.run(["uvx", "-q", "--from", "policyengine-core==3.54.0", "policyengine-core", *command, "--base-ref", base], cwd=TREE, env=env, capture_output=True, text=True); bad |= c.returncode
            with capsys.disabled(): print(f"EXTRA core 3.54.0 {' '.join(command)} against {base}: exit {c.returncode}\n{c.stdout[-5000:]}\n{c.stderr[-2500:]}", flush=True)
    finally:
        git("reset", "-q", "--soft", base)
    assert not bad
