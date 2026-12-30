"""Which states stop when pay is entered by month, in three versions of policyengine-us. YEARS, OUTNAME. Runs on GitHub's runner. US + core hub, 30 December 2026."""
import json, os, pathlib, subprocess, sys, threading, time
HERE = pathlib.Path(__file__).resolve().parent
CORE = next(p for p in sys.path if "/runtime/core-" in p)
V = {"2.276.19": "adf8e54a8676db7c5f2c46bf21fdad6284bba4dd", "2.299.4": "2ec09456168ab71e67636fb3cd03c2cd23a3412e", "2.299.11": "9ef86e9dd8bf27e43fa2d5823c973d4a02496f8b"}
YEARS = [int(y) for y in os.environ.get("YEARS", "2023").split()]
KINDS = ["pay by month and for the year, parent and child", "pay, then unemployment, by month", "pay by month, single adult", "pay by month, parent and child", "yearly pay"]
OUT = pathlib.Path("out/monthly"); OUT.mkdir(parents=True, exist_ok=True); start = time.time(); R = {}; lock = threading.Lock()
say = lambda *a: print(f"[{time.time() - start:5.0f} s]", *a, flush=True)


def work(name, sha):
    tree = f"/w/m-{name}"
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(4):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", tree, "checkout", "-q", "--detach", sha], check=True)
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{tree!r}]; sys.argv=['child',{tree!r}]; runpy.run_path({str(HERE / 'monthly_child.py')!r}, run_name='__main__')"
    p = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=dict(os.environ))
    for year in YEARS:
        for kind in KINDS:
            p.stdin.write(json.dumps({"kind": kind, "year": year}) + "\n"); p.stdin.flush(); line = p.stdout.readline()
            if not line:
                say(name, "ENDED with code", p.wait()); return
            a = json.loads(line)
            with lock:
                R[f"{name}|{year}|{kind}"] = a
                (OUT / f"{os.environ.get('OUTNAME', 'result')}.json").write_text(json.dumps(R))
            say(name, year, kind, "stops:", len(a["stops"]), " ".join(sorted(a["stops"])), a["seconds"], "s", *([next(iter(a["stops"].values()))[:200]] if a["stops"] else []))
    p.stdin.close()


T = [threading.Thread(target=work, args=x) for x in V.items()]
[t.start() for t in T]; [t.join() for t in T]
say("done:", len(R), "of", len(V) * len(YEARS) * len(KINDS))
