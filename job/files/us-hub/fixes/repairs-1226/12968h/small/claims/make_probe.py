"""Writes probe YAML files with the hand amounts of the new commit (own.new_f). python3 -I -B make_probe.py"""
import sys, pathlib, json
H = pathlib.Path(__file__).parent; sys.path.insert(0, str(H)); import own, datetime as dt
from count import load
N = dict(h="mt_ui_high_quarter_wages", s="mt_ui_second_high_quarter_wages", b="mt_ui_base_period_wages", weeks="weeks_unemployed", earned="mt_ui_gross_weekly_earnings", day="unemployment_insurance_benefit_year_start_day",
         was_paid="unemployment_insurance_received_in_prior_benefit_year", covered="unemployment_insurance_insured_wages_since_prior_benefit_year", paid_entered="mt_ui_benefits_already_paid_reported")
MONEY = ("h", "s", "b", "earned", "covered", "paid_entered")
money = lambda v: str(v // 100) if v % 100 == 0 else f"{v / 100:.2f}"
num = lambda v: f"{float(v):.2f}".rstrip("0").rstrip(".")
def person(e, i, reported=True):
    out = []
    for k, n in N.items():
        if k == "paid_entered" and not reported: continue
        d = {y: x.get(k) for y, x in sorted(e.items())}
        d = {y: v for y, v in d.items() if v is not None and (k in ("weeks", "paid_entered") or v or (k == "covered" and e[y]["was_paid"]))}
        if d: out.append(f"{n}: {{" + ", ".join(f"{y}: " + (money(v) if k in MONEY else ("true" if v else "false") if k == "was_paid" else str(v)) for y, v in d.items()) + "}")
    return f"      person{i}: {{" + ", ".join(out) + "}"
def case(name, year, part, f, reported=True):
    ids = ", ".join(f"person{i}" for i in range(1, len(part) + 1))
    return "\n".join([f"- name: {name}", f"  period: {year}", "  absolute_error_margin: 0.01", "  input:", "    people:", *[person(e, i, reported) for i, e in enumerate(part, 1)], "    households:", "      household:", f"        members: [{ids}]",
        f"        state_code: {{{year - 1}: MT, {year}: MT}}", "  output:", "    mt_ui:", f"      {year}: [{', '.join(num(f(e, year)) for e in part)}]", ""])
def batches(title, claims, f=own.new_f, size=100, reported=True):
    out = []
    for year in sorted({y for y, _ in claims}):
        mine = [e for y, e in claims if y == year]
        for at in range(0, len(mine), size):
            part = mine[at:at + size]
            out.append(case(f"{title}, {year}, {at + 1} to {at + len(part)}.", year, part, f, reported))
    return out
def shape(A, B):
    """complete entries for one claim in both years, the day too (as in the check's omit.py)"""
    base = []
    for t, R in (("a", A), ("b", B)):
        for y, e, l, k in R:
            e = {q: dict(x) for q, x in e.items()}; x = e[y]
            if y - 1 not in e or x["day"] >= 0 or x.get("paid_entered") is not None: continue
            if t == "b":
                if k.endswith("older claim"): continue
                e[y - 1]["day"] = (own.first(y, x["day"]) - dt.date(y - 1, 1, 1)).days + 1
            if own.one(e, y): base.append((y, e, l))
    return base
if __name__ == "__main__":
    A, B = load("r6451.json"), load("r13452.json"); five = [(y, {y: x}) for y, x, h in json.load(open(H / "group5000.json"))]
    a = batches("Invented claims", [(y, e) for y, e, *_ in A]) + batches("Blank start day last year", [(y, e) for y, e, *_ in B]) + batches("Only the January test refuses", five)
    base = shape(A, B); hist, wk = [], []
    for y, e, l in base:
        if e[y - 1]["was_paid"]: q = {k: dict(v) for k, v in e.items()}; q[y - 1].update(was_paid=False, covered=0); hist.append((y, q))
        q = {k: dict(v) for k, v in e.items()}; q[y - 1]["weeks"] = None; wk.append((y, q))
    b = batches("History left out of last year", hist) + batches("Weeks left out of last year", wk)
    (H / "A.yaml").write_text("\n".join(a)); (H / "B.yaml").write_text("\n".join(b)); print(len(A), len(B), len(five), "|", len(hist), len(wk), (H / "A.yaml").stat().st_size, (H / "B.yaml").stat().st_size)
