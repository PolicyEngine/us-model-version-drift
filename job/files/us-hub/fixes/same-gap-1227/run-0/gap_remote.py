"""On a GitHub runner: fetch each public commit, calculate the homes on it, one after another, and compare."""
import os, pathlib, subprocess, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, OUT = pathlib.Path(__file__).resolve().parent, "/tmp/gap"
os.makedirs(OUT, exist_ok=True)
MAIN = "ef7a17f70f204b50a2faabc86fedf88c5f4ed8dd"
BEFORE = {"in_ssp_rcap": "ec64117906bbaad11f105520cdf225e216ac4a3d", "va_tanf": "1de2222009b1f9870e41bfd6f6e3551d4a4de176", "ar_tea": "cf113d4eff05c859526041b3ef7cf673c7123e68",
          "nd_tanf": "738f408e4bfe9a80b8fd57a0cf3b0925e7ba7525", "ia_cca": "07e7e2051649feabffcd2ec81a8a7e16ee84f885", "dc_ccsp": "f990c175027b084389fec698a083ced134f13732"}
AFTER = {"in_ssp_rcap": "4811dd78ac34743993222f465ae2122d1d926bd8", "va_tanf": "cf113d4eff05c859526041b3ef7cf673c7123e68", "ar_tea": "ee1d8830c0711f2389dcbbb9fa1d583e6cabd249",
         "nd_tanf": "07e7e2051649feabffcd2ec81a8a7e16ee84f885", "ia_cca": "8205d4335eb4cd4e0c75b4bfc341747ef9f9522b", "dc_ccsp": "62c637a6d1cc3a1ccf1e13db51ec5d13be38840f"}
FOLLOWUP = {"ar_tea": "63a1f2072fc97ef960d0196af7fe9ab1d06798d2", "va_tanf": "0bc7d10bb3a69797d8dfcdc6a74574ac0edfe767"}
PROGS = os.environ.get("PROGS", ",".join(BEFORE)).split(",")
print("core", CORE.rsplit("-", 1)[-1], "main", MAIN, flush=True)


def go(label, sha, progs, script="gap.py", *more):
    tree = f"/tmp/tree-{sha[:10]}"
    if label == "patched":
        tree = f"/tmp/patched-{progs}"
        subprocess.run(["rm", "-rf", tree]); subprocess.run(["cp", "-r", f"/tmp/tree-{MAIN[:10]}", tree], check=True)
        sys.path.insert(0, str(F))
        import patches
        patches.apply(progs, tree)
    if not os.path.exists(tree):
        subprocess.run(["git", "init", "-q", tree], check=True)
        for tried in range(3):
            if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
                break
            time.sleep(20)
        subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
    argv = [str(F / script), tree, label, progs, OUT, *more]
    code = f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {tree!r}, {str(F)!r}]\nos.chdir({tree!r})\nsys.argv = {argv!r}\nrunpy.run_path(sys.argv[0], run_name='__main__')"
    print("#####", label, sha[:10], progs, flush=True)
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
    print("rc", r, flush=True)
    return r


def compare(prog):
    subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys, runpy\nsys.path.insert(0, {str(F)!r})\nsys.argv = ['compare.py', {OUT!r}, {prog!r}, '30']\nrunpy.run_path({str(F / 'compare.py')!r}, run_name='__main__')"])
    sys.stdout.flush()


if __name__ == "__main__":
    import json
    for prog in PROGS:
        go("before", BEFORE[prog], prog)
        go("after", AFTER[prog], prog)
        go("main", MAIN, prog)
        for label, where in (("patched", "PATCH"), ("followup", FOLLOWUP.get(prog))):
            try:
                if label == "patched":
                    import patches
                    prog in patches.P and go("patched", MAIN, prog)
                elif where:
                    go("followup", where, prog)
            except Exception as x:
                print(label, prog, "NOT RUN:", type(x).__name__, str(x)[:300], flush=True)
        compare(prog)
        if os.path.exists(f"{OUT}/alone-{prog}.json") and json.load(open(f"{OUT}/alone-{prog}.json")):
            go("before", BEFORE[prog], prog, "gap.py", "alone")
            go("main", MAIN, prog, "gap.py", "alone")
            if all(os.path.exists(f"{OUT}/alone-{prog}-{w}.json") for w in ("before", "main")):
                b, m = (json.load(open(f"{OUT}/alone-{prog}-{w}.json")) for w in ("before", "main"))
                print("ALONE, the whole of 2026: before > main")
                for (name, x), (_, z) in zip(b, m):
                    print("  ", name, "::", x if isinstance(x, str) else round(x, 2), ">", z if isinstance(z, str) else round(z, 2))
        for sha in (BEFORE[prog], AFTER[prog]):
            subprocess.run(["rm", "-rf", f"/tmp/tree-{sha[:10]}"])
        sys.stdout.flush()
