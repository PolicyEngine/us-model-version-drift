"""One person aged 70 with high medical bills in each 209(b) state: SSI in no month, June, January to November, all year, on main and on the first version."""
import subprocess, sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from repair_lib import BASE, HERE, OUT, TMP, WS, child, git, main_tree

FIRST = TMP / "first-tree"
if len(sys.argv) < 2:
    main_tree()
    OUT.mkdir(parents=True, exist_ok=True)
    git("worktree", "add", "--detach", str(FIRST), "HEAD")
    subprocess.run(["git", "-C", str(FIRST), "apply", str(WS / "in/fixes.patch")], check=True)
    running = [(label, child(tree, HERE / "repair_209b.py", label, log=OUT / f"209b-{label}.log")) for label, tree in (("main", BASE), ("first", FIRST))]
    for label, process in running:
        print("=====", label, "exit", process.wait(), "\n" + (OUT / f"209b-{label}.log").read_text()[-14000:], flush=True)
    sys.exit()

from policyengine_us import Simulation

Y, ALL = "2026", range(1, 13)
for state in ("CT", "HI", "IL", "MN", "MO", "NH", "ND", "VA"):
    for label, on in (("never", []), ("June", [6]), ("January to November", range(1, 12)), ("all year", ALL)):
        person = dict(age={Y: 70}, social_security_retirement={Y: 24_000}, other_medical_expenses={Y: 18_000}, bank_account_assets={Y: 500},
                      ssi={f"2026-{m:02d}": 0 for m in ALL}, receives_ssi={f"2026-{m:02d}": m in on for m in ALL})
        s = Simulation(situation=dict(people={"a": person}, households={"h": {"members": ["a"], "state_code": {Y: state}}}))
        names = ("is_209b_ssi_recipient_for_medicaid", "is_209b_ssi_recipient_income_eligible_for_medicaid", "is_optional_senior_or_disabled_asset_eligible", "is_medicaid_eligible", "medicaid_cost")
        print(state, label.ljust(20), {n: s.calculate(n, 2026)[0].item() for n in names}, flush=True)
