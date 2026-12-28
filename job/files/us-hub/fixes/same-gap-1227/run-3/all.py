"""On a GitHub runner: fetch policyengine-us at each public commit, run run.py there one after another, then compare.py."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(__file__).resolve().parent
MAIN = "ef7a17f70f204b50a2faabc86fedf88c5f4ed8dd"
JOBS = {"before-LA": ("8205d4335eb4cd4e0c75b4bfc341747ef9f9522b", "LA"), "before-CA": ("4c023516e3c2ab211581d53a8f945a84e163b639", "CA"), "before-IN": ("2ea6a476409e8ddde6dcf445394211c009160842", "IN"),
        "before-NM": ("1d09d97a1c68b03138725438c89ab1f6e0bd2f9e", "NM"), "before-FCC": ("6a9ee92801b447e5deb2ff3063919cba037ad1c5", "FCC"), "before-WIC": ("c966ad4119d2e1084b0643483e642dd30e206bd5", "WIC"),
        "after-LA": ("6a9ee92801b447e5deb2ff3063919cba037ad1c5", "LA"), "after-CA": ("fef77bb1e20b7101c8fca1ece5810f4759df675f", "CA"), "after-NM": ("5b011e743ecdc465a4ce86f1169ee6564cb76e7a", "NM")}
progs = os.environ.get("PROGS", "LA,CA,IN,NM,FCC,WIC").split(",")
todo = [(f"before-{p}", *JOBS[f"before-{p}"]) for p in progs] + [("main", MAIN, ",".join(progs))]
if os.environ.get("AFTER"):
    todo += [(k, *JOBS[k]) for k in JOBS if k.startswith("after-") and JOBS[k][1] in progs]
repair = os.environ.get("REPAIR", "")
if repair:
    todo += [("repair", MAIN, repair), ("repairB", MAIN, "LA")]
for label, sha, what in todo:
    tree = f"/w/tree-{label}"
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(4):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
    if label.startswith("repair"):
        subprocess.run([sys.executable, "-I", str(F / "repair.py"), tree, label], check=True)
    print("COMMIT", label, sha, "core", CORE.rsplit("-", 1)[-1], flush=True)
    code = f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\nsys.argv = ['run.py', {tree!r}, {str(F)!r}, {label!r}, {what!r}]\nrunpy.run_path({str(F / 'run.py')!r}, run_name='__main__')"
    if subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode:
        print("FAILED", label, flush=True)
result = subprocess.run([sys.executable, "-I", "-B", str(F / "compare.py"), str(F), ",".join(progs)]).returncode
sys.stdout.flush()
if repair:  # the repository's own cases on the repaired copy
        tree = "/w/tree-repair"
        base = f"{tree}/policyengine_us/tests/policy/baseline/gov/states"
        for path in (f"{base}/la/ldoe/ccap", f"{base}/ca/cdss/tanf/cash"):
            code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\nsys.argv = ['policyengine-core', 'test', {path!r}, '-c', 'policyengine_us']\nfrom policyengine_core.scripts.policyengine_command import main\nmain()"
            try:
                done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True, timeout=1500)
                print("OWN CASES", path.split("/gov/")[-1], "rc", done.returncode, "|", " | ".join((done.stdout + done.stderr).strip().splitlines()[-6:])[-900:], flush=True)
            except subprocess.TimeoutExpired:
                print("OWN CASES", path.split("/gov/")[-1], "took more than 25 minutes", flush=True)
        code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {MAIN!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nmain()"
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True, timeout=900)
        print("CHECK FORMULAS rc", done.returncode, "|", " | ".join((done.stdout + done.stderr).strip().splitlines()[-8:])[-900:], flush=True)
sys.exit(result)
