"""Run a command with a memory cap and a time cap: capped.py [--rss-gb 2] [--timeout 600] [--peak-file F] -- <command...>

Exit code: the command's own, or 137 with "run_capped: killed (rss|timeout)" on stderr."""
import argparse, os, signal, subprocess, sys, time

parser = argparse.ArgumentParser()
parser.add_argument("--rss-gb", "--mem-gb", type=float, default=2)
parser.add_argument("--timeout", type=float, default=600)
parser.add_argument("--max-pause-credit", type=float)
parser.add_argument("--peak-file")
split = sys.argv.index("--")
options = parser.parse_args(sys.argv[1:split])
start = time.time()
child = subprocess.Popen(sys.argv[split + 1:], start_new_session=True)
peak, why = 0, None
while child.poll() is None:
    total = 0
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            fields = open(f"/proc/{name}/stat").read().rsplit(")", 1)[1].split()
        except OSError:
            continue
        if int(fields[3]) == child.pid:  # the session id: every descendant that stays in it
            total += int(fields[21]) * os.sysconf("SC_PAGE_SIZE")
    peak = max(peak, total)
    if total > options.rss_gb * 1e9:
        why = "rss"
    elif time.time() - start > options.timeout:
        why = "timeout"
    if why:
        os.killpg(child.pid, signal.SIGKILL)
        child.wait()
        break
    time.sleep(0.25)
if options.peak_file:
    open(options.peak_file, "w").write(str(peak // 1024))
if why:
    print(f"run_capped: killed ({why}) at {total / 1e9:.2f} GB after {time.time() - start:.0f} s", file=sys.stderr)
    sys.exit(137)
sys.exit(child.returncode if child.returncode >= 0 else 128 - child.returncode)
