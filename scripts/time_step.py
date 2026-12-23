"""Time income_tax for 2026 on one fixed household sample of policyengine-us's default data file.

The file is public: https://huggingface.co/datasets/policyengine/populace-us, populace_us_2024.h5 at tag
populace-us-2024-spm-20260909, sha256 6496cc4393d4d3c6574f76eca231de5898c803b9067645591fd5c4d3e65aee84. The engine downloads it
and checks that sha256 itself.

usage: time_step.py OUT_FOLDER added|rehearsal|sizematch LIMIT_MINUTES

Prints and saves seconds, memory and progress; it saves no dollar totals and no household ids. The sample is rebuilt from
fixed seeds, and its fingerprint must match the recorded one, or the script stops before it computes.
  added      7,862 households. Already timed elsewhere, so it scales one machine to another.
  rehearsal  3,869 households. A short step that will also be timed elsewhere on the same engine.
  sizematch  31,182 households. The step to time.
Exit codes: 0 finished, 3 wrong sample, 4 still computing at the limit (the time so far is saved).
"""
import gc, hashlib, importlib.metadata as md, json, os, platform, random, resource, sys, threading, time
import numpy as np

out, mode, limit_s = sys.argv[1], sys.argv[2], float(sys.argv[3]) * 60
SEED, EXTRA_SEED, DRAWS_A, DRAWS_B, YEAR = 20261220, 20261221, 45000, 30000, 2026
DRAWS = 4000 if mode == "rehearsal" else DRAWS_A
FIRST = ["employee_medicare_tax", "employer_medicare_tax", "self_employment_medicare_tax", "employment_income"]
WANT = {"added": (7862, "5446f8cce24e5bbee29a72cef039cf3257b071980926b16b529cab0455b0380a"),
        "rehearsal": (3869, "db534d330403447462536f8725de7327f599f40f0f344ca90200be8f94d0f650"),
        "sizematch": (31182, "985396b3c8c0d0de2ebc7c613be42d13054dadafd698dc9c8ef7fb2bdf47a330")}
real_choice = np.random.choice
calls = [0]
start = time.monotonic()
lock, now = threading.Lock(), {"step": "start", "t0": start}
os.makedirs(out, exist_ok=True)
log = open(os.path.join(out, f"{mode}.jsonl"), "x", buffering=1)


def memory_now(field):
    """VmRSS or VmSwap of this process in MB. None where /proc is missing."""
    try:
        return next(int(x.split()[1]) // 1024 for x in open("/proc/self/status") if x.startswith(field + ":"))
    except (OSError, StopIteration):
        return None


def note(event, **more):
    # cpu_s and major_faults are running totals: subtract two rows for one step. Many major faults, or cpu_s far below the
    # elapsed time, mean the machine was waiting on memory or on others, so the time can't be scaled.
    use = resource.getrusage(resource.RUSAGE_SELF)
    row = {"event": event, "s": round(time.monotonic() - start, 1), "cpu_s": round(use.ru_utime + use.ru_stime, 1),
           "major_faults": use.ru_majflt, "peak_mb": use.ru_maxrss // (1024 if sys.platform == "linux" else 1048576),
           "rss_mb": memory_now("VmRSS"), "swap_mb": memory_now("VmSwap"), "load1": round(os.getloadavg()[0], 1), **more}
    with lock:
        log.write(json.dumps(row) + "\n")
        print(json.dumps(row), flush=True)


def draws(a, size=None, replace=True, p=None):
    """Stands in for the one numpy.random.choice call that subsample makes."""
    np.random.choice = real_choice
    calls[0] += 1
    assert size == DRAWS and replace and p is None, (size, replace, p is None)
    ids = np.asarray(a)

    def draw(n):          # the seeding subsample itself uses
        random.seed(str(SEED))
        np.random.seed(random.randint(0, 2**32 - 1))
        return real_choice(ids, n, p=None, replace=True)

    if mode == "rehearsal":
        return draw(DRAWS)
    b, everything = draw(DRAWS_B), draw(DRAWS_A)
    added = everything[~np.isin(everything, b)]
    if mode == "added":
        return added
    never = ids[~np.isin(ids, everything)]
    return np.concatenate([b, np.random.default_rng(EXTRA_SEED).choice(never, len(set(added.tolist())), replace=False)])


def watch(sim):
    """Every 30 s, which branches are open; at the limit, save the time so far and end the process."""
    while True:
        time.sleep(min(30, limit_s / 4))
        step, spent = now["step"], time.monotonic() - now["t0"]
        try:
            branches = sorted(sim.branches)
        except Exception as error:
            branches = [repr(error)]
        note("progress", step=step, step_s=round(spent, 1), branches=branches)
        if step == "income_tax" and spent > limit_s:
            note("limit", step=step, step_s=round(spent, 1), finished=False)
            os._exit(4)


def main():
    from policyengine_us import Microsimulation
    note("imported", mode=mode, python=platform.python_version(), machine=platform.machine(), cpus=os.cpu_count(),
         run=os.environ.get("GITHUB_RUN_ID"), commit=os.environ.get("ENGINE_SHA"),
         **{p: md.version(p) for p in ("policyengine-us", "policyengine-core", "numpy")})
    sim = Microsimulation()
    note("built", households=len(sim.populations["household"].ids))
    np.random.choice = draws
    try:
        sim = sim.subsample(n=DRAWS, seed=SEED, quantize_weights=False) or sim
    finally:
        np.random.choice = real_choice
    gc.collect()
    ids = sorted(np.asarray(sim.populations["household"].ids).tolist())
    got = (len(ids), hashlib.sha256(json.dumps(ids).encode()).hexdigest())
    ok = calls[0] == 1 and got == WANT[mode]
    note("sampled", households=got[0], sample_sha256=got[1], ok=ok)
    if not ok:
        sys.exit(3)
    threading.Thread(target=watch, args=(sim,), daemon=True).start()
    for name in [*FIRST, "income_tax"]:
        now.update(t0=time.monotonic(), step=name)
        sim.calculate(name, YEAR)
        spent = time.monotonic() - now["t0"]
        now.update(step="done")          # so the limit can't fire on a step that has ended
        note("step", step=name, step_s=round(spent, 1), finished=True)


if __name__ == "__main__":
    main()
