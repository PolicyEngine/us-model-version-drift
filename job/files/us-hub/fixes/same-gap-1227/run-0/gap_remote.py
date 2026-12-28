"""On a GitHub runner: fetch each public commit, calculate the homes on it, one after another, and compare."""
import os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, OUT = pathlib.Path(__file__).resolve().parent, "/tmp/gap"
os.makedirs(OUT, exist_ok=True)
MAIN = "ef7a17f70f204b50a2faabc86fedf88c5f4ed8dd"
BEFORE = {"in_ssp_rcap": "ec64117906bbaad11f105520cdf225e216ac4a3d", "va_tanf": "1de2222009b1f9870e41bfd6f6e3551d4a4de176", "ar_tea": "cf113d4eff05c859526041b3ef7cf673c7123e68",
          "nd_tanf": "738f408e4bfe9a80b8fd57a0cf3b0925e7ba7525", "ia_cca": "07e7e2051649feabffcd2ec81a8a7e16ee84f885", "dc_ccsp": "f990c175027b084389fec698a083ced134f13732"}
PROGS = os.environ.get("PROGS", ",".join(BEFORE)).split(",")
print("core", CORE.rsplit("-", 1)[-1], "main", MAIN, flush=True)


def go(label, sha, progs, script="gap.py", *more):
    tree = f"/tmp/tree-{sha[:10]}"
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
    subprocess.run(["rm", "-rf", tree]) if label == "before" else None
    return r


if __name__ == "__main__":
    for prog in PROGS:
        go("before", BEFORE[prog], prog)
        go("main", MAIN, prog)
        subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys, runpy\nsys.path.insert(0, {str(F)!r})\nsys.argv = ['compare.py', {OUT!r}, {prog!r}, '33']\nrunpy.run_path({str(F / 'compare.py')!r}, run_name='__main__')"])
        sys.stdout.flush()
