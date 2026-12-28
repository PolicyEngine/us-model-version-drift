"""On a GitHub runner: before, the newest main and two trial repairs, two calculations at a time; then the programs' own cases with the repairs."""
import concurrent.futures as cf, json, os, pathlib, subprocess, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, OUT, BEGAN = pathlib.Path(__file__).resolve().parent, "/tmp/check", time.time()
os.makedirs(OUT, exist_ok=True)
MAIN = "c0e735812e3b78e7b65fe4a681a078dc82e84a26"
BEFORE = {"in_ssp_rcap": "ec64117906bbaad11f105520cdf225e216ac4a3d", "va_tanf": "1de2222009b1f9870e41bfd6f6e3551d4a4de176", "ar_tea": "cf113d4eff05c859526041b3ef7cf673c7123e68",
          "nd_tanf": "738f408e4bfe9a80b8fd57a0cf3b0925e7ba7525", "ia_cca": "07e7e2051649feabffcd2ec81a8a7e16ee84f885", "dc_ccsp": "f990c175027b084389fec698a083ced134f13732"}
FOLDER = {"in_ssp_rcap": "in/fssa/ssp", "va_tanf": "va/dss/tanf", "ar_tea": "ar/dhs/tea", "nd_tanf": "nd/dhs/tanf", "ia_cca": "ia/hhs/cca", "dc_ccsp": "dc/dhs/ccsp"}
LABELS = ["ar_tea", "dc_ccsp", "ia_cca", "ia_27", "va_tanf", "nd_tanf", "in_ssp_rcap"]
VAR = lambda label: "ia_cca" if label == "ia_27" else label


def tree(sha):
    path = f"/tmp/tree-{sha[:10]}"
    if not os.path.exists(path):
        subprocess.run(["git", "init", "-q", path], check=True)
        for tried in range(4):
            if not subprocess.run(["git", "-C", path, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
                break
            time.sleep(20)
        subprocess.run(["git", "-C", path, "checkout", "-q", "FETCH_HEAD"], check=True)
        have = subprocess.run(["git", "-C", path, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        assert have == sha, (have, sha)
    return path


def python(path, code, limit=1500):
    try:
        r = subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {path!r}, {str(F)!r}]\nos.chdir({path!r})\n" + code], capture_output=True, text=True, timeout=limit)
        return r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        return 124, f"stopped after {limit} s"


def calc(path, name, label, *more):
    argv = [str(F / "calc.py"), path, name, label, OUT, *more]
    code, said = python(path, f"sys.argv = {argv!r}\nrunpy.run_path(sys.argv[0], run_name='__main__')")
    lines = said.splitlines()
    return "\n".join(x[:500] for x in (lines[-4:] if not code else lines[-14:])) + (f"\n rc {code} {name} {label}" if code else "")


def patched(which, prog):
    import patches
    path = f"/tmp/{which}-{prog}"
    if not os.path.exists(path):
        subprocess.run(["cp", "-r", tree(MAIN), path], check=True)
        patches.apply(which, prog, path)
    return path


def cases(path, prog, what):
    folder = f"{path}/policyengine_us/tests/policy/baseline/gov/states/{FOLDER[prog]}"
    t = time.time()
    code, said = python(path, f"import policyengine_us\nprint('pe-us', policyengine_us.__file__)\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [{folder!r}], {{'verbose': False}}))", 1300)
    lines = [x for x in said.splitlines() if x.startswith(("FAILED", "ERROR", "pe-us", "E  ")) or " passed" in x or " failed" in x or "stopped" in x]
    return f"CASES {what} {prog} rc {code} {round(time.time() - t)} s\n" + "\n".join("     " + x[:300] for x in lines[:1] + lines[1:-1][:16] + lines[-1:]), code


def show(text):
    print(text, flush=True)


if __name__ == "__main__":
    print("core", CORE.rsplit("-", 1)[-1], "main", MAIN, flush=True)
    tree(MAIN)
    for sha in BEFORE.values():
        tree(sha)
    for which in ("fix0", "fix1"):
        for prog in BEFORE:
            if prog != "in_ssp_rcap":
                try:
                    patched(which, prog)
                except Exception as x:
                    show(f"PATCH {which} {prog} FAILED: {type(x).__name__} {str(x)[:300]}")
                    subprocess.run(["rm", "-rf", f"/tmp/{which}-{prog}"])
    show(f"trees ready after {round(time.time() - BEGAN)} s")
    with cf.ThreadPoolExecutor(2) as pool:
        jobs = {}
        for label in LABELS:
            prog = VAR(label)
            jobs[label] = [pool.submit(calc, tree(BEFORE[prog]), "before", label), pool.submit(calc, tree(MAIN), "main", label)]
            jobs[label] += [pool.submit(calc, f"/tmp/{w}-{prog}", w, label) for w in ("fix0", "fix1") if os.path.exists(f"/tmp/{w}-{prog}")]
        for label in LABELS:
            for job in jobs[label]:
                show(job.result())
            code, said = python(str(F), f"sys.argv = ['compare.py', {OUT!r}, {label!r}]\nrunpy.run_path({str(F / 'compare.py')!r}, run_name='__main__')")
            show(said if not code else said[-6000:])
        show(f"counts done after {round(time.time() - BEGAN)} s")
        chosen = [l for l in LABELS if os.path.exists(f"{OUT}/alone-{l}.json") and json.load(open(f"{OUT}/alone-{l}.json"))]
        alone = {l: [pool.submit(calc, tree(BEFORE[VAR(l)]), "before", l, "alone"), pool.submit(calc, tree(MAIN), "main", l, "alone")] for l in chosen}
        for l in chosen:
            for job in alone[l]:
                job.result()
            try:
                rows = [json.load(open(f"{OUT}/alone-{l}-{w}.json")) for w in ("before", "main")]
                show(f"ALONE, the whole year, {l}: before > main")
                for b, m in zip(*rows):
                    show(f"   {b[0]} :: " + " > ".join(str(x if isinstance(x, str) else round(x, 2)) for _, x in (b, m)))
            except Exception as x:
                show(f"ALONE {l}: {type(x).__name__} {str(x)[:200]}")
        for which in ("fix0", "fix1"):
            left = [p for p in ("ar_tea", "dc_ccsp", "va_tanf", "ia_cca", "nd_tanf") if os.path.exists(f"/tmp/{which}-{p}")]
            if time.time() - BEGAN > 6000:
                show(f"CASES {which} NOT RUN: no time left"); break
            for prog, job in [(p, pool.submit(cases, f"/tmp/{which}-{p}", p, which)) for p in left]:
                text, code = job.result()
                show(text)
                if code and which == "fix0" and time.time() - BEGAN < 6400:
                    show(cases(tree(MAIN), prog, "main")[0])
    show(f"ended after {round(time.time() - BEGAN)} s")
