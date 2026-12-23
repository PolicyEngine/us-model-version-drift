"""Why the new answers with uneven months differ from main with every month filled: every program on each list, in both runs."""
import pickle, sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
PLAN = [(2023, 260, 5113), (2027, 260, 77003), (2026, 330, 40971)]
if len(sys.argv) < 2:
    from chk_lib import BASE, HERE, OUT, REPO, TMP, run_all, worktree

    worktree(BASE)
    run_all([(f"why-{x}-{y}", t, HERE / "chk_why.py", [TMP / f"why-{x}-{y}.pkl", y, n, s, m]) for y, n, s in PLAN for x, t, m in (("main", BASE, "any"), ("new", REPO, "vary"))], 2)
    for y, *_ in PLAN:
        try:
            a, b = (pickle.load(open(TMP / f"why-{x}-{y}.pkl", "rb")) for x in ("main", "new"))
        except FileNotFoundError:
            print(y, "missing", *((OUT / f"why-{x}-{y}.log").read_text()[-1200:] for x in ("main", "new")), sep="\n")
            continue
        print("######", y)
        for rule in a["rules"]:
            p, q = a["rules"][rule], b["rules"][rule]
            for i in [i for i in range(len(p)) if p[i] != q[i]]:
                rows = [f"{n}: {a['lists'][rule][n][i]:.0f} -> {b['lists'][rule][n][i]:.0f}" for n in a["lists"][rule] if (a["lists"][rule][n][i] > 0) != (b["lists"][rule][n][i] > 0)]
                print(rule, i, bool(p[i]), "->", bool(q[i]), "|", "; ".join(rows) or "NO LISTED PROGRAM DIFFERS")
        c = b["rules"]
        print("Part D people with an MSP month", int((b["msp"] > 0).sum()), "of whom not deemed", int(((b["msp"] > 0) & ~c["part_d_lis_deemed_eligible"]).sum()),
              "| part-year MSP", int(((b["msp"] > 0) & (b["msp"] < 12)).sum()), "| deemed with no MSP month", int(((b["msp"] == 0) & c["part_d_lis_deemed_eligible"]).sum()))
    sys.exit()
import numpy as np
from chk_lib import households, set_flags
from policyengine_us import Simulation
from policyengine_us.model_api import MONTH, add
from policyengine_us.system import system
from policyengine_core.periods import period as make

out, year, count, seed, mode = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
sim = Simulation(situation=households(count, seed, year))
set_flags(sim, year, mode, seed)
when = make(year)
p = system.parameters(f"{year}-01-01")
names = {"is_lifeline_eligible": [*p.gov.fcc.lifeline.categorical_eligibility, *p.gov.fcc.lifeline.tribal_categorical_eligibility, "is_lifeline_income_eligible"],
         "dc_liheap_eligible": ["snap", "tanf", "ssi", "receives_snap", "receives_tanf", "receives_ssi", "dc_liheap_income_eligible"],
         "part_d_lis_deemed_eligible": ["part_d_lis_automatic_enrollment", "msp_eligible", "medicaid_enrolled", "ssi", "receives_ssi", "is_ssi_recipient_for_medicaid"]}
flag = lambda n: system.variables[n].definition_period == MONTH and system.variables[n].value_type is bool
result = dict(rules={}, lists={})
for rule, listed in names.items():
    group = sim.populations[system.variables[rule].entity.key]
    result["rules"][rule] = np.asarray(sim.calculate(rule, year))
    result["lists"][rule] = {n: np.asarray(sum(add(group, m, [n]).astype(float) for m in when.get_subperiods(MONTH)) if flag(n) else add(group, when, [n]).astype(float))
                             for n in listed if n in system.variables and (system.variables[n].entity.key == group.entity.key or not group.entity.is_person)}
result["msp"] = sum(np.asarray(sim.calculate("msp_eligible", f"{year}-{m:02d}")).astype(int) for m in range(1, 13))
pickle.dump(result, open(out, "wb"))
