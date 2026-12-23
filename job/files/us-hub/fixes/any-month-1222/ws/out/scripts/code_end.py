"""Reforms that calculate reported SNAP receipt, read by Lifeline on both trees; then time and memory for a large batch of households."""
import sys, time

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from code_lib import BASE, HERE, OUT, REPO, changed, child, main_tree

if len(sys.argv) < 2:
    main_tree()
    OUT.mkdir(parents=True, exist_ok=True)
    rules = ",".join(p.rsplit("/", 1)[1][:-3] for p in changed())
    for label, tree in (("main", BASE), ("new", REPO)):
        log = OUT / f"reforms-{label}.log"
        print(f"===== reforms {label} exit", child(tree, HERE / "code_end.py", "reforms", log=log).wait(), log.read_text()[-5000:], flush=True)
    for order, copies, turns in (("deemed", 1, (1,)), ("deemed", 40, (1, 2)), ("rules", 14, (1, 2)), ("net", 14, (1, 2)), ("rules", 30, (1,))):
        for turn in turns:
            for label, tree in (("main", BASE), ("new", REPO)):
                log = OUT / f"clock-{order}-{copies}-{label}-{turn}.log"
                code = child(tree, HERE / "code_clock.py", order, label, rules, copies, log=log).wait()
                print(f"===== {order} x{copies} {label} turn {turn} exit {code}\n", log.read_text()[-900:], flush=True)
    sys.exit()

import importlib.util, pathlib

import policyengine_us

path = pathlib.Path(policyengine_us.__file__).parent / "tests/test_head_start_school_meal_qualifying_months.py"
spec = importlib.util.spec_from_file_location("reform_cases", path)
cases = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cases)
for name, receipt in (("report_snap_receipt_from_last_months_snap", None), ("define_snap_receipt_for_snap_eligibility", {"2025-12": True}), ("add_snap_to_snap_receipt", None),
                      ("report_no_snap_receipt_from_july", None), ("report_no_snap_receipt_until_june", None)):
    for rule in ("is_lifeline_eligible", "ca_care_categorically_eligible"):
        try:
            sim = cases.simulation_with(getattr(cases, name), cases.puerto_rico_and_georgia_since_2024(cases.SNAP_FROM_OCTOBER, receipt))
            begin = time.time()
            answer = sim.calculate(rule, 2025).tolist()
            print(name, rule, answer, "receipt read for", len(cases.known_periods(sim, "receives_snap")), "months,", round(time.time() - begin, 1), "s", flush=True)
        except Exception as error:
            print(name, rule, "raises", type(error).__name__, str(error)[:200], flush=True)
