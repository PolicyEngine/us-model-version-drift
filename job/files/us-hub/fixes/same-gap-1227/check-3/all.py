"""On a GitHub runner: fetch policyengine-us at each public commit, run run.py there one after another, then compare.py and the programs' own cases."""
import pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(__file__).resolve().parent
OLD, NEW = "ef7a17f70f204b50a2faabc86fedf88c5f4ed8dd", "c0e735812e3b78e7b65fe4a681a078dc82e84a26"
todo = [("old", OLD, "LA,CA,IN,FCC,WIC,NM"), ("before-LA", "8205d4335eb4cd4e0c75b4bfc341747ef9f9522b", "LA"), ("new", NEW, "LA,CA,IN,FCC,WIC,NM"), ("A", NEW, "LA,CA"), ("R", NEW, "LA,CA"),
        ("before-CA", "4c023516e3c2ab211581d53a8f945a84e163b639", "CA"), ("before-IN", "2ea6a476409e8ddde6dcf445394211c009160842", "IN"), ("before-NM", "1d09d97a1c68b03138725438c89ab1f6e0bd2f9e", "NM"),
        ("before-FCC", "6a9ee92801b447e5deb2ff3063919cba037ad1c5", "FCC"), ("before-WIC", "c966ad4119d2e1084b0643483e642dd30e206bd5", "WIC")]


def python(tree, code, **k):
    return subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n" + code], **k)


for label, sha, what in todo:
    tree = f"/w/tree-{label}"
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(4):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
    if label in "AR":
        subprocess.run([sys.executable, "-I", str(F / "repairs.py"), tree, label], check=True)
    print("COMMIT", label, sha, "core", CORE.rsplit("-", 1)[-1], flush=True)
    if python(tree, f"sys.argv = ['run.py', {tree!r}, {str(F)!r}, {label!r}, {what!r}]\nrunpy.run_path({str(F / 'run.py')!r}, run_name='__main__')").returncode:
        print("FAILED", label, flush=True)
result = subprocess.run([sys.executable, "-I", "-B", str(F / "compare.py"), str(F)]).returncode
sys.stdout.flush()
tree = "/w/tree-R"
base = f"{tree}/policyengine_us/tests/policy/baseline/gov/states"
for path in (f"{base}/la/ldoe/ccap", f"{base}/ca/cdss/tanf/cash"):
    try:
        done = python(tree, f"sys.argv = ['policyengine-core', 'test', {path!r}, '-c', 'policyengine_us']\nfrom policyengine_core.scripts.policyengine_command import main\nmain()", capture_output=True, text=True, timeout=1500)
        print("OWN CASES", path.split("/gov/")[-1], "rc", done.returncode, "|", " | ".join((done.stdout + done.stderr).strip().splitlines()[-5:])[-700:], flush=True)
    except subprocess.TimeoutExpired:
        print("OWN CASES", path.split("/gov/")[-1], "took more than 25 minutes", flush=True)
sys.exit(result)
