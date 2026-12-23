"""Time and memory, main against the change. A batch of 1,000 made-up households is repeated to 40,000 (Extra Help) and 14,000 (everything else)."""
import sys, time

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from code_lib import BASE, HERE, OUT, REPO, changed, child, main_tree

if len(sys.argv) < 2:
    main_tree()
    OUT.mkdir(parents=True, exist_ok=True)
    rules = ",".join(p.rsplit("/", 1)[1][:-3] for p in changed())
    for order, copies in (("deemed", 40), ("net", 14), ("rules", 14)):
        for turn in (1, 2) if order == "deemed" else (1,):
            for label, tree in (("main", BASE), ("new", REPO)):
                log = OUT / f"clock-{order}-{label}-{turn}.log"
                code = child(tree, HERE / "code_clock.py", order, label, rules, copies, log=log).wait()
                print(order, label, "exit", code, log.read_text()[-900:], flush=True)
    sys.exit()

import resource

import numpy as np
from code_lib import households, set_flags

order, label, rules, copies = sys.argv[1], sys.argv[2], sys.argv[3].split(","), int(sys.argv[4])
from policyengine_us import Simulation
from policyengine_us.system import system

small = Simulation(situation=households(1000, 9, 2026, system))
set_flags(small, 2026, "vary", 9)
populations = system.instantiate_entities()
for key, population in populations.items():
    source = small.populations[key]
    population.count = source.count * copies
    population.ids = np.arange(population.count)
    if not population.entity.is_person:
        population.members_entity_id = np.concatenate([source.members_entity_id + k * source.count for k in range(copies)])
        population.members_role = np.tile(source.members_role, copies)
big = Simulation(populations=populations)
entered = 0
for name, variable in system.variables.items():
    holder = small.populations[variable.entity.key]._holders.get(name)
    for period in holder.get_known_periods() if holder else []:
        if period.unit == "eternity" or period.start.year in (2025, 2026):
            array = holder.get_array(period)
            if hasattr(array, "decode_to_str"):
                array = array.decode_to_str()
            elif array.dtype.kind == "f":  # NaN marks a person the situation gives no value
                array = np.where(np.isnan(array), variable.default_value, array)
            big.set_input(name, period, np.tile(array, copies))
            entered += 1
print(label, big.populations["household"].count, "households", big.populations["person"].count, "people,", entered, "inputs", flush=True)


def clock(title, names):
    begin = time.time()
    for name in names:
        big.calculate(name, 2026)
    print(f"  {title}: {time.time() - begin:.1f} s, peak {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB", flush=True)


if order == "deemed":
    clock("Extra Help deeming alone", ["part_d_lis_deemed_eligible"])
elif order == "net":
    clock("household net income", ["household_net_income"])
    clock("then every changed rule", rules)
else:
    clock("every changed rule alone", rules)
    # The repeated copies must give the same answers as the first copy.
    value = np.asarray(big.calculate("part_d_lis_deemed_eligible", 2026)).reshape(copies, -1)
    print("  copies agree:", bool((value == value[0]).all()), "deemed", int(value[0].sum()))
