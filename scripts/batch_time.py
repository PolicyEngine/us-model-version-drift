"""How long, and how much memory, one batch of a data file takes on one version of the model. One batch a process. No totals: times, memory, counts and a check code for each result.
    python -B batch_time.py BUILD.h5 OUT.json LABEL RUN YEAR START HOUSEHOLDS VARIABLES
START: first household by its place in the file (0, or first|third|two_thirds|last). VARIABLES: names with commas, worked out in this order."""
import hashlib, json, os, sys, threading, time
from importlib.metadata import version
import numpy as np
import trial

GB = 1e9


def memory():
    """Memory this process holds now, swap included, in GB."""
    d = dict(l.split(":", 1) for l in open("/proc/self/status") if l.startswith(("VmRSS", "VmSwap"))); return sum(int(v.split()[0]) for v in d.values()) * 1024 / GB


class Peak(threading.Thread):
    def __init__(self): super().__init__(daemon=True); self.top = 0.0
    def run(self):
        while True: self.top = max(self.top, memory()); time.sleep(0.25)


def cut(file, start, count):
    """Every row of every entity that belongs to these households, in the file's order."""
    ids = file.read("household", ["household_id"]).household_id.to_numpy(); mine = np.zeros(len(ids), bool); mine[start:start + count] = True; assert mine.sum() == count
    people = file.read("person", ["person_household_id"] + [f"person_{u}_id" for u in trial.GROUPS]); inside = np.isin(people.person_household_id.to_numpy(), ids[mine])
    t = {"person": file.read("person", keep=inside), "household": file.read("household", keep=mine)}
    for u in trial.GROUPS:
        a = people[f"person_{u}_id"].to_numpy(); assert not np.isin(a[~inside], np.unique(a[inside])).any(), f"a {u} crosses the batch"
        t[u] = file.read(u, keep=np.isin(file.read(u, [f"{u}_id"])[f"{u}_id"].to_numpy(), a[inside]))
    return t, len(ids)


def main():
    path, out, label, run, year, start, count, names = sys.argv[1:9]; year, count, names = int(year), int(count), names.split(",")
    file = trial.File(path); n = file.rows("household"); start = {"first": 0, "third": n // 3, "two_thirds": 2 * n // 3, "last": n - count}.get(start) if not start.isdigit() else int(start)
    tables, n = cut(file, start, count); fips = tables["household"].state_fips.to_numpy(int)
    o = dict(label=label, run=run, year=year, households_in_file=n, start=start, households=count, people=len(tables["person"]),
             households_in=dict(Colorado=int((fips == 8).sum()), Virginia=int((fips == 51).sum()), Missouri=int((fips == 29).sum()), states=int(len(np.unique(fips)))),
             households_by_state={int(c): int(k) for c, k in zip(*np.unique(fips, return_counts=True))},
             model=f"policyengine-us {version('policyengine-us')} ({label}), policyengine-core {version('policyengine-core')}", processor=next((l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), ""))
    print(json.dumps(o), flush=True)
    from policyengine_us.system import system
    known = [v for v in names if v in system.variables]; o["missing"] = [v for v in names if v not in known]
    before = memory(); watch = Peak(); watch.start(); wall, cpu = time.perf_counter(), time.process_time()
    sim = trial.simulate(tables, year, **(dict(spm=dict(geography_kind=os.environ["SPM_GEOGRAPHY"])) if os.environ.get("SPM_GEOGRAPHY") else {})); o["seconds_to_load"] = round(time.perf_counter() - wall, 1); steps = {}
    for v in known:
        a = time.perf_counter(); x = np.asarray(sim.calculate(v, year, **(dict(map_to=os.environ["MAP_TO"]) if os.environ.get("MAP_TO") else {})).values); x = x.astype(str) if x.dtype.kind in "OSU" else x
        steps[v] = dict(seconds=round(time.perf_counter() - a, 1), peak_gb_so_far=round(watch.top, 2), check=hashlib.sha256(x.tobytes()).hexdigest()[:16], records_not_zero=int(np.count_nonzero(x)) if x.dtype.kind in "biuf" else None)
        print(v, steps[v], flush=True)
        o |= dict(seconds=round(time.perf_counter() - wall, 1), cpu_seconds=round(time.process_time() - cpu, 1), gb_before=round(before, 2), peak_gb=round(max(watch.top, memory()), 2), steps=steps, finished=v == known[-1], run_date=trial.now()); trial.save(out, o)
    print(f"done: {o['seconds']} s, peak {o['peak_gb']} GB", flush=True)


if __name__ == "__main__": main()
