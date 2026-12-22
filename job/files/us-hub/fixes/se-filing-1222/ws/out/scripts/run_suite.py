"""Run one group of policyengine-us tests, file batches in separate processes.

GROUP=irs      the whole gov/irs YAML folder
GROUP=readers  gov/aca, gov/hhs and the folders of the states that read the filing variables
GROUP=self     every other YAML file that names a self-employment input
GROUP=python   code_health, and every Python test that names a self-employment input or a filing variable
GROUP=mutants  breaks in the formula, each of which the new cases must catch

A file that fails is run again alone, with the change and with the two variable files as they were before it.
"""
import concurrent.futures, os, pathlib, re, subprocess, sys, time

WS = pathlib.Path(__file__).resolve().parents[2]
REPO = WS / "repo"
TESTS = "policyengine_us/tests"
B = f"{TESTS}/policy/baseline/gov"
GROUP = os.environ.get("GROUP", "irs")
OUT = WS / "out" / "results"
OUT.mkdir(parents=True, exist_ok=True)
LOG = open(OUT / f"{GROUP}.log", "w")
ENV = dict(os.environ, POLICYENGINE_BATCH_WORKERS="2", PYTEST_ADDOPTS="-rfE")
BIN = pathlib.Path(sys.executable).parent
ENV["PATH"] = f"{BIN}:{ENV['PATH']}"
SELF = re.compile(r"self_employment|farm_operations_income")
FILING = re.compile(r"tax_unit_is_required_to_file|tax_unit_is_filer|files_return_for_aca_ptc")
FORMULA = REPO / "policyengine_us/variables/gov/irs/tax_unit_is_required_to_file.py"
NET = REPO / "policyengine_us/variables/gov/irs/tax/self_employment/taxable_self_employment_income.py"


def say(text):
    print(text, flush=True)
    LOG.write(text + "\n")
    LOG.flush()


def run(command, note=""):
    began = time.time()
    done = subprocess.run([str(c) for c in command], cwd=REPO, env=ENV, capture_output=True, text=True, errors="replace")
    text = done.stdout + done.stderr
    counts = re.findall(r"=+ (.*?(?:passed|failed|error|skipped).*?) =+", text)
    LOG.write(f"\n##### {note or command} rc {done.returncode}\n{text[-60000:] if done.returncode else text[-1500:]}\n")
    say(f"rc {done.returncode} {round(time.time() - began)} s {note or ' '.join(map(str, command))[:200]} :: {'; '.join(counts)[:600]}")
    return done.returncode, text


def yaml_command(files):
    return [BIN / "policyengine-core", "test", *files, "-c", "policyengine_us"]


def python_command(files):
    return [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *files]


def base_check(files, command):
    """The same files with the two variables as they were before the change."""
    paths = ["policyengine_us/variables/gov/irs/tax_unit_is_required_to_file.py", "policyengine_us/variables/gov/irs/tax_unit_is_filer.py"]
    saved = {p: (REPO / p).read_text() for p in paths}
    for p in paths:
        (REPO / p).write_text(subprocess.run(["git", "show", f"HEAD:{p}"], cwd=REPO, check=True, capture_output=True, text=True).stdout)
    try:
        for f in files:
            code, _ = run(command([f]), f"BEFORE THE CHANGE {f}")
            say(f"{'FAILS BEFORE TOO' if code else 'NEW FAILURE'}: {f}")
    finally:
        for p, text in saved.items():
            (REPO / p).write_text(text)


def batches(files, command, size, workers=2):
    groups = [files[i:i + size] for i in range(0, len(files), size)]
    failing = []
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(lambda g: (g, run(command(g), f"{len(g)} files from {g[0]}")[0]), groups))
        again = [f for g, code in results if code for f in g]
        alone = list(pool.map(lambda f: (f, run(command([f]), f"ALONE {f}")[0]), again))
    failing = [f for f, code in alone if code]
    say(f"{len(files)} files, {len(failing)} failing: {failing}")
    base_check(failing, command)


def find(suffix, pattern):
    found = []
    for path in sorted((REPO / TESTS).rglob(f"*{suffix}")):
        if "microsimulation" not in path.parts and pattern.search(path.read_text(errors="replace")):
            found.append(path.relative_to(REPO).as_posix())
    return found


READERS = [f"{B}/aca", f"{B}/hhs"] + [f"{B}/states/{s}" for s in ("nm", "ri", "nj", "dc", "wa", "ct", "md")]
subprocess.run(["bash", "./update_itemization.sh"], cwd=REPO, check=False)  # as the repository's own test jobs do

if GROUP == "irs":
    code, text = run([sys.executable, f"{TESTS}/test_batched.py", f"{B}/irs", "--mode", "per-subdir", "--workers", "2"], "gov/irs")
    say("\n".join(sorted(set(re.findall(r"(?m)^.*(?:FAILED|passed|failed).*$", text))))[-6000:])
elif GROUP == "readers":
    for folder in READERS:
        code, text = run([sys.executable, f"{TESTS}/test_batched.py", folder, "--batches", "1"], folder)
        say("\n".join(sorted(set(re.findall(r"(?m)^.*(?:FAILED|passed|failed).*$", text))))[-3000:])
elif GROUP == "self":
    files = [f for f in find(".yaml", re.compile(SELF.pattern + "|" + FILING.pattern)) if not f.startswith((f"{B}/irs/", *(r + "/" for r in READERS)))]
    if os.environ.get("ONLY") == "single":
        single = [f for f in files if "/contrib/" in f or "/reform/" in f]
        say(f"{len(files)} YAML files, {len(single)} of them run here, one at a time")
        done = os.environ.get("DONE", "").split(",")
        single = [f for f in single if pathlib.Path(f).name not in done]
        # A file with many reforms can pass 14 GB in one process, so it runs in pieces of 5 cases.
        pieces = []
        for f in single:
            head, *cases = re.split(r"(?m)^(?=- name:)", (REPO / f).read_text())
            say(f"{f}: {len(cases)} cases")
            for i in range(0, len(cases), 5):
                piece = f[:-5] + f"_piece_{i // 5}.yaml"
                (REPO / piece).write_text(head + "".join(cases[i:i + 5]))
                pieces.append(piece)
        batches(pieces, yaml_command, 1, workers=1)
        say("DONE self, single files")
        sys.exit(0)
    part = int(os.environ.get("PART", "0"))
    files = files[part::2] if "PART" in os.environ else files
    single = [f for f in files if "/contrib/" in f or "/reform/" in f]
    say(f"part {part}: {len(files)} YAML files, {len(single)} of them run alone")
    # The repository's own batch runner, which starts a new process when memory runs short.
    sys.path.insert(0, str(REPO / TESTS))
    os.chdir(REPO)
    os.environ.update(ENV, POLICYENGINE_BATCH_MEMORY_BUDGET_MB="4500")
    import test_batched
    test_batched.ADMISSION = test_batched.Admission()
    plain = [f for f in files if f not in single]
    groups = [plain[i:i + 12] for i in range(0, len(plain), 12)] + [[f] for f in single]
    results = test_batched.run_batches_concurrently(groups, 2)
    test_batched.ADMISSION.stopped = True
    again = set()
    for (name, result), group in zip(results, groups):
        counts = re.findall(r"=+ (.*?(?:passed|failed|error|skipped).*?) =+", result["output"])
        say(f"{result['status']} {round(result['elapsed'])} s {len(group)} files from {group[0]} :: {'; '.join(counts)[:400]}")
        if result["status"] != "passed":
            named = {f for f in group if re.search(r"(?m)^(FAILED|ERROR).*" + re.escape(pathlib.Path(f).name), result["output"])}
            again |= named or set(group)
            LOG.write(result["output"][-40000:])
    alone = [f for f in sorted(again) if run(yaml_command([f]), f"ALONE {f}")[0]]
    say(f"{len(files)} files, {len(alone)} failing: {alone}")
    base_check(alone, yaml_command)
elif GROUP == "python":
    changed = subprocess.run(["git", "diff", "--name-only", "HEAD"], cwd=REPO, check=True, capture_output=True, text=True).stdout.split()
    changed = [f for f in changed if f.endswith(".py")]
    run([sys.executable, "-m", "ruff", "format", "--diff", *changed], "ruff format")
    run([sys.executable, "-m", "ruff", "check", *changed], "ruff check")
    files = [f for f in find(".py", re.compile(SELF.pattern + "|" + FILING.pattern)) if pathlib.Path(f).name.startswith("test_")]
    files = [f for f in files if "/code_health/" not in f and not f.endswith("test_batched.py")]
    say(f"{len(files)} Python test files besides code_health")
    if "PART" in os.environ:
        # The files the first run did not reach, one at a time, in three parts.
        del ENV["POLICYENGINE_BATCH_WORKERS"]
        part = int(os.environ["PART"])
        if part == 0:
            run(python_command([f"{TESTS}/code_health/test_batched_yaml_collection.py"]), "test_batched_yaml_collection.py")
            run(python_command([f"{TESTS}/core/{n}.py" for n in ("test_eitc_elective_deferral_invariants", "test_filing_requirement_dependent_invariants", "test_filing_requirement_invariants")]), "the batch that held the failing grid test")
        rest = files[24:][part::3]
        say(f"part {part}: {len(rest)} files")
        batches(rest, python_command, 1, workers=1)
        say("DONE python part")
        sys.exit(0)
    batches([f"{TESTS}/code_health"], python_command, 1)
    batches(files, python_command, 3)
elif GROUP == "mutants":
    cases = [f"{B}/irs/tax_unit_is_required_to_file.yaml", f"{B}/irs/tax_unit_is_required_to_file_dependents.yaml", f"{B}/irs/tax_unit_is_filer.yaml",
             f"{B}/irs/self_employment/taxable_self_employment_income.yaml", f"{B}/irs/credits/earned_income/eitc_filer_gate.yaml",
             f"{B}/hhs/medicaid/income/medicaid_household_size.yaml"]
    checks = [f"{TESTS}/core/{n}.py" for n in ("test_filing_requirement_invariants", "test_filing_requirement_dependent_invariants",
                                              "test_dependent_worksheet_earned_income_invariants", "test_disability_filing_invariants")]
    if os.environ.get("ONLY") == "python":
        cases = []
    say("With the change:")
    if cases:
        run(yaml_command(cases), "yaml")
    run(python_command(checks), "python")
    mask, test = '            person("is_tax_unit_head_or_spouse", period)\n            & (', '(person("taxable_self_employment_income", period) > 0)'
    last = "            | has_self_employment_income\n"
    whole = FORMULA.read_text()
    block = whole[whole.index("        has_self_employment_income = "):whole.index("        return (\n")]
    breaks = {
        "no section 6017 test": (FORMULA, last, ""),
        "dependents count": (FORMULA, block, f"        has_self_employment_income = tax_unit.any({test})\n\n"),
        "head only": (FORMULA, 'person("is_tax_unit_head_or_spouse", period)\n            & (', 'person("is_tax_unit_head", period)\n            & ('),
        "capped by the wage base": (FORMULA, 'person("taxable_self_employment_income", period)', 'person("social_security_taxable_self_employment_income", period)'),
        "profit instead of net earnings": (FORMULA, test, '(person("self_employment_income", period) >= 400)'),
        "couple's earnings added": (FORMULA, block, '        has_self_employment_income = tax_unit.sum(person("is_tax_unit_head_or_spouse", period) * add(person, period, ["self_employment_income", "farm_operations_income", "partnership_self_employment_net_earnings"])) * 0.9235 >= 400\n\n'),
        "a loss does not offset": (FORMULA, test, '((max_(0, person("self_employment_income", period)) + max_(0, person("farm_operations_income", period)) + person("partnership_self_employment_net_earnings", period)) * 0.9235 >= 400)'),
        "$400 exactly is excused": (NET, "net_sei < p.self_employment", "net_sei <= p.self_employment"),
    }
    for name, (path, old, new) in breaks.items():
        text = path.read_text()
        assert text.count(old) == 1, (name, text.count(old))
        path.write_text(text.replace(old, new))
        try:
            for command, note in ((yaml_command(cases), "yaml"), (python_command(checks), "python")):
                if note == "yaml" and not cases:
                    continue
                code, output = run(command, f"BREAK {name}: {note}")
                failed = sorted(set(re.findall(r"(?m)^FAILED (.*)$", output)))
                say(f"{'CAUGHT' if code else 'MISSED'} {name} by {note}: {len(failed)} failing: " + " | ".join(f[-150:] for f in failed[:12]))
        finally:
            path.write_text(text)
say("DONE " + GROUP)
