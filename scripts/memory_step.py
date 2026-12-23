"""Memory of seven policyengine-us variables for 2026 on one fixed household sample of the engine's default data file.

The file is public: https://huggingface.co/datasets/policyengine/populace-us, populace_us_2024.h5 at tag
populace-us-2024-spm-20260909. This script checks the sha256 of the copy the engine loads.

usage: memory_step.py OUT_FILE.jsonl

Saves and prints memory, seconds, branch names and versions; no dollar totals, household rows or ids. The 31,182-household sample is
rebuilt from fixed seeds, and its fingerprint must match the recorded one, or the script stops before it computes.
A reading (in_use_mb) is VmRSS plus VmSwap of this process, every 5 s. Freed memory is handed back just before each variable.
Exit codes: 0 finished, 3 wrong data or sample, 5 memory can't be read. Linux only.
"""
import ctypes, gc, hashlib, importlib.metadata as md, json, os, platform, random, sys, threading, time
import numpy as np

SEED, EXTRA_SEED, DRAWS_A, DRAWS_B, YEAR = 20261220, 20261221, 45000, 30000, 2026
VARIABLES = ["employee_medicare_tax", "employer_medicare_tax", "self_employment_medicare_tax", "employment_income", "income_tax",
             "household_net_income", "employer_payroll_tax_fixed_employer_cost_change"]
SAMPLE = (31182, "985396b3c8c0d0de2ebc7c613be42d13054dadafd698dc9c8ef7fb2bdf47a330")
DATA_SHA256 = "6496cc4393d4d3c6574f76eca231de5898c803b9067645591fd5c4d3e65aee84"
EVERY_S = 5
STATUS = "/proc/self/status"
real_choice = np.random.choice
start = time.monotonic()
lock = threading.Lock()
now = {"step": None, "t0": start}
calls = [0]
log = None


def memory():
    """VmRSS and VmSwap in MB; an unreadable field raises."""
    got = {}
    with open(STATUS) as f:
        for line in f:
            if line.startswith(("VmRSS:", "VmSwap:")):
                got[line.split(":")[0]] = int(line.split()[1]) / 1024
    return got["VmRSS"], got["VmSwap"]


def note(event, **more):
    """One row, read and written under one lock, so rows are in time order and none belongs to the step before or after.

    from_s is the time just before the read and s the time just after, so a read held up by a long formula shows as a gap."""
    with lock:
        before = round(time.monotonic() - start, 2)
        rss, swap = memory()
        row = {"event": event, "from_s": before, "s": round(time.monotonic() - start, 2), "in_use_mb": round(rss + swap, 1), "rss_mb": round(rss, 1),
               "swap_mb": round(swap, 1), **more}
        if event == "reading":
            if now["step"] is None:
                return
            row.update(step=now["step"], step_s=round(time.monotonic() - now["t0"], 1))
        elif event == "step_start":
            now.update(step=more["step"], t0=time.monotonic())
        elif event == "step_end":
            row["step_s"] = round(time.monotonic() - now["t0"], 1)
            now["step"] = None
        log.write(json.dumps(row) + "\n")
        print(json.dumps(row), flush=True)


def hand_back():
    """Free what Python no longer uses, then give the freed memory back to the system."""
    gc.collect()
    ctypes.CDLL("libc.so.6").malloc_trim(0)


def draws(a, size=None, replace=True, p=None):
    """Stands in for the one numpy.random.choice call that subsample makes."""
    np.random.choice = real_choice
    calls[0] += 1
    assert size == DRAWS_A and replace and p is None, (size, replace, p is None)
    ids = np.asarray(a)

    def draw(n):          # the seeding subsample itself uses
        random.seed(str(SEED))
        np.random.seed(random.randint(0, 2**32 - 1))
        return real_choice(ids, n, p=None, replace=True)

    b, everything = draw(DRAWS_B), draw(DRAWS_A)
    added = everything[~np.isin(everything, b)]
    never = ids[~np.isin(ids, everything)]
    return np.concatenate([b, np.random.default_rng(EXTRA_SEED).choice(never, len(set(added.tolist())), replace=False)])


def data_file():
    """The default data file the engine will load, found in the local download cache by the engine's own address."""
    from huggingface_hub import hf_hub_download
    from policyengine_us.system import DEFAULT_DATASET

    address, tag = DEFAULT_DATASET.removeprefix("hf://datasets/").split("@")
    owner, repo, name = address.split("/", 2)
    return hf_hub_download(f"{owner}/{repo}", name, repo_type="dataset", revision=tag)


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def watch(sim):
    """A reading every EVERY_S seconds while a step runs. If memory can't be read the run ends: it could not be judged."""
    while True:
        time.sleep(EVERY_S)
        try:
            branches = sorted(sim.branches)
        except Exception:          # most likely the engine changed the dictionary while it was being listed
            branches = None
        try:
            note("reading", branches=branches)
        except BaseException as error:
            print(f"memory could not be read: {error!r}", flush=True)
            os._exit(5)


def main():
    global log
    log = open(sys.argv[1], "x", buffering=1)
    from policyengine_us import Microsimulation

    note("imported", python=platform.python_version(), machine=platform.machine(), cpus=os.cpu_count(), run=os.environ.get("GITHUB_RUN_ID"),
         attempt=os.environ.get("GITHUB_RUN_ATTEMPT"), job=os.environ.get("JOB_LABEL"), commit=os.environ.get("ENGINE_SHA"), every_s=EVERY_S,
         **{p: md.version(p) for p in ("policyengine-us", "policyengine-core", "numpy", "pandas")})
    got = sha256(data_file())
    note("data", sha256=got, ok=got == DATA_SHA256)
    if got != DATA_SHA256:
        sys.exit(3)
    sim = Microsimulation()
    note("built", households=len(sim.populations["household"].ids))
    np.random.choice = draws
    try:
        sim = sim.subsample(n=DRAWS_A, seed=SEED, quantize_weights=False) or sim
    finally:
        np.random.choice = real_choice
    ids = sorted(np.asarray(sim.populations["household"].ids).tolist())
    got = (len(ids), hashlib.sha256(json.dumps(ids).encode()).hexdigest())
    ok = calls[0] == 1 and got == SAMPLE
    note("sampled", households=got[0], sample_sha256=got[1], ok=ok)
    if not ok:
        sys.exit(3)
    del ids
    threading.Thread(target=watch, args=(sim,), daemon=True).start()
    for name in VARIABLES:
        hand_back()
        note("step_start", step=name)
        sim.calculate(name, YEAR)
        note("step_end", step=name)
    note("done")


if __name__ == "__main__":
    main()
