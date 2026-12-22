"""Every batch of a share of the file, one after another, each in its own process: python -B sweep.py BUILD.h5 OUTFOLDER LABEL RUN YEAR SHARE SHARES HOUSEHOLDS VARIABLES
A batch that runs past LIMIT seconds or past the memory it may use is stopped and written down as stopped. One line a batch; counts, times and check codes only."""
import json, os, subprocess, sys, time
import trial
path, out, label, run, year, share, shares, count, names = sys.argv[1:10]; share, shares, count = int(share), int(shares), int(count); LIMIT, CAP_GB = 3000, 45
os.makedirs(out, exist_ok=True); n = trial.File(path).rows("household"); starts = list(range(0, n, count)); mine = starts[share::shares]; began = time.time()
print(f"{label}: share {share} of {shares}, {len(mine)} of {len(starts)} batches", flush=True)
for a in mine:
    size = min(count, n - a); f = f"{out}/{label}-{a:06d}.json"; log = f"{out}/{label}-{a:06d}.log"; t = time.time()
    if t - began > 19500: json.dump(dict(start=a, stopped="no time left in this job"), open(f, "w")); continue
    with open(log, "w") as l: code = subprocess.Popen([sys.executable, "-B", "-W", "ignore", os.path.join(os.path.dirname(__file__), "batch_time.py"), path, f, label, run, year, str(a), str(size), names], stdout=l, stderr=subprocess.STDOUT)
    why = None
    while code.poll() is None:
        time.sleep(1)
        try: held = sum(int(x.split()[1]) for x in open(f"/proc/{code.pid}/status") if x.startswith(("VmRSS", "VmSwap"))) / 1e6
        except (OSError, ProcessLookupError): held = 0
        if time.time() - t > LIMIT or held > CAP_GB: why = f"stopped at {time.time() - t:.0f} s and {held:.1f} GB"; code.kill()
    d = json.load(open(f)) if os.path.exists(f) else dict(start=a, label=label)
    if code.returncode: d["stopped"] = why or f"exit code {code.returncode}"; d["last_lines"] = open(log).read()[-1500:]
    json.dump(d, open(f, "w"), indent=1); os.remove(log)
    print(a, d.get("people"), d.get("households_in"), d.get("seconds"), "s", d.get("peak_gb"), "GB", d.get("stopped", ""), flush=True)
