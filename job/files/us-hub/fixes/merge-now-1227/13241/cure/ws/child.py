import collections, gc, os, sys, threading, time

import numpy as np

START, LIMIT = time.time(), float(os.environ["LIMIT"])
KIND, TREE, OUT = os.environ["KIND"], os.environ["TREE"], os.environ["OUT"]
say = lambda *a: print(f"[{time.time() - START:7.1f}]", *a, flush=True)


def memory():
    rows = dict(line.split(":", 1) for line in open("/proc/self/status") if line.startswith("Vm"))
    return " ".join(f"{k} {int(rows[k].split()[0]) / 1e6:.2f}" for k in ("VmRSS", "VmHWM", "VmSwap"))


from policyengine_core.simulations import Simulation as S

own, whole, calls, branch_time = (collections.Counter() for _ in range(4))
stack, opened = [], []
run_formula, get_branch = S._run_formula, S.get_branch


def timed(self, variable, *a, **k):
    began = time.time()
    stack.append([variable.name, self.branch_name, 0.0])
    try:
        return run_formula(self, variable, *a, **k)
    finally:
        spent = time.time() - began
        _, _, inside = stack.pop()
        own[variable.name] += spent - inside
        whole[variable.name] += spent
        calls[variable.name] += 1
        branch_time[self.branch_name] += spent - inside
        if stack:
            stack[-1][2] += spent


def branching(self, name="branch", clone_system=False):
    known = name in self.branches or name == self.branch_name
    began = time.time()
    branch = get_branch(self, name, clone_system)
    if not known:
        opened.append(name)
        if KIND == "full":
            say("opened", name, f"in {time.time() - began:.1f} s;", memory(), "| for", " > ".join(s[0] for s in stack[-4:]))
    return branch


S._run_formula, S.get_branch = timed, branching


def tables():
    say("formula calls", sum(calls.values()), "| branches opened", len(opened), "|", memory())
    print("own time by branch:", [(n, round(t, 1)) for n, t in branch_time.most_common(20)])
    print("own time:", [(n, round(t, 1), calls[n]) for n, t in own.most_common(45)])
    print("whole time:", [(n, round(t, 1), calls[n]) for n, t in whole.most_common(45)], flush=True)


def held():
    rows = dict(line.split(":", 1) for line in open("/proc/self/status") if line.startswith("Vm"))
    return (int(rows["VmRSS"].split()[0]) + int(rows["VmSwap"].split()[0])) / 1e6


def watch():
    last = 0
    while True:
        time.sleep(0.5)
        full = KIND == "full" and held() > 15.2
        if time.time() - last > 45:
            last = time.time()
            say("at", memory(), "calls", sum(calls.values()), "|", " > ".join(f"{s[0]}@{s[1]}" for s in list(stack)[-5:]))
        if full or time.time() - START > LIMIT:
            say("MEMORY" if full else "LIMIT", "reached; stack", [f"{s[0]}@{s[1]}" for s in list(stack)])
            tables()
            os._exit(9)


threading.Thread(target=watch, daemon=True).start()
from policyengine_us import Microsimulation
from policyengine_us.system import DEFAULT_DATASET

say("imported")
if KIND == "full":
    sim = Microsimulation()
    say("built:", {n: p.count for n, p in sim.populations.items()}, memory())
    for name in ("spm_unit_allocated_housing_subsidy", "spm_measurement_adults"):
        began = time.time()
        np.asarray(sim.calculate(name, 2024))
        say("DONE", name, f"{time.time() - began:.1f} s;", memory())
    tables()
else:
    from policyengine_us.tools.calculate_chunked import _EntityTables, _load_dataset

    import fcntl

    one = open(f"{OUT}/one-at-a-time", "w")
    fcntl.flock(one, fcntl.LOCK_EX)
    source = _EntityTables(_load_dataset(DEFAULT_DATASET))
    household = source.years[0].household
    say("household columns with state:", [c for c in household.columns if "state" in c or "fips" in c][:9])
    if "state_fips" in household:
        chosen = household.state_fips.to_numpy().astype(int) == 27
    else:
        chosen = household.state_code.astype(str).to_numpy() == "MN"
    masks = {entity: chosen[owners] for entity, owners in source.positions.items()}
    chunk = source.chunk(masks)
    del source
    gc.collect()
    fcntl.flock(one, fcntl.LOCK_UN)
    say("cut out", int(chosen.sum()), "households of", len(chosen), memory())
    MONTHLY = ["mn_mfip", "mn_mfip_food_assistance", "mn_mfip_housing_assistance_grant", "mn_mfip_snap_without_housing_grant", "mn_mfip_takes_snap_instead", "snap_normal_allotment", "is_snap_eligible", "snap"]
    YEARLY = ["tanf", "snap", "housing_assistance", "mn_eap", "household_net_income"]
    kept = {}
    for order in ("plain", "late months first"):
        sim = Microsimulation(dataset=chunk)
        say(order, {n: p.count for n, p in sim.populations.items()})
        for year in (2024, 2026) if order == "plain" else (2026,):
            if order != "plain":
                for month in (11, 3, 12):
                    np.asarray(sim.calculate("mn_mfip_snap_without_housing_grant", f"{year}-{month:02}"))
            for name in YEARLY:
                try:
                    kept[f"{order} {name} {year}"] = np.asarray(sim.calculate(name, year))
                except Exception as error:
                    say("no", name, repr(error)[:200])
            for name in MONTHLY:
                for month in range(1, 13):
                    kept[f"{order} {name} {year}-{month:02}"] = np.asarray(sim.calculate(name, f"{year}-{month:02}"))
            say(order, year, "families with an amount:", {n: int(sum((kept[f"{order} {n} {year}-{m:02}"] > 0).sum() for m in range(1, 13))) for n in MONTHLY}, "branches", len(opened))
    apart = [k for k in kept if k.startswith("late") and not np.array_equal(kept[k], kept[k.replace("late months first", "plain")])]
    say("order of the months matters for", len(apart), apart[:10])
    np.savez(f"{OUT}/small-{TREE}.npz", **kept)
    say("branches opened", len(opened), collections.Counter(opened).most_common(12))
    tables()
say("END")
