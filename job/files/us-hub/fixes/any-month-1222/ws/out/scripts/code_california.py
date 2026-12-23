"""California's Medicare Savings Program asset limit falls on 1 July 2027: one person, every input the same in all months, on both trees."""
import ast, sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from code_lib import BASE, HERE, OUT, REPO, child, main_tree

if len(sys.argv) < 2:
    main_tree()
    OUT.mkdir(parents=True, exist_ok=True)
    for label, tree in (("main", BASE), ("new", REPO)):
        log = OUT / f"california-{label}.log"
        print(label, "exit", child(tree, HERE / "code_california.py", label, log=log).wait(), log.read_text()[-3000:], flush=True)
    node = ast.parse('add(person, period, ["receives_ssi"], options=[ADD]) > 0').body[0].value.left
    match node:
        case ast.Call(func=ast.Name(id="add"), args=[_, ast.Name(id="period"), ast.List(elts=items) | ast.Tuple(elts=items), *_]):
            print("the new check flags a read that asks Core for all twelve months")
        case _:
            print("the new check leaves an all-months read alone")
    sys.exit()

from policyengine_us import Simulation

for year in (2022, 2026, 2027, 2028):
    y = str(year)
    s = Simulation(situation=dict(
        people={"a": {"age": {y: 70}, "medicare_enrolled": {y: True}, "social_security_retirement": {y: 14_000}, "bank_account_assets": {y: 50_000}, "medicare_part_d_enrolled": {y: True}, "takes_up_part_d_lis_if_eligible": {y: True}, "medicaid_enrolled": {y: False}, "part_d_lis_deemed_in_second_half": {str(year - 1): False}}},
        households={"h": {"members": ["a"], "state_code": {y: "CA"}}}))
    v = lambda name, period=year: s.calculate(name, period)[0].item()
    print(year, "MSP by month", [int(v("msp_eligible", f"{year}-{m:02d}")) for m in range(1, 13)], "deemed", v("part_d_lis_deemed_eligible"), "Extra Help", round(v("part_d_lis"), 2), "net income", round(v("household_net_income"), 2), flush=True)
