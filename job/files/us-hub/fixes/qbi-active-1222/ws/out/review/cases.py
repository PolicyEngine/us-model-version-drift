"""Hand-worked cases. "main" and "change" are the deductions expected before and after the change, worked out by hand.

Half of self-employment tax is income x 0.9235 x 0.0765. The filer is 40, in Texas, with 50,000 of wages, unless stated."""
P, S, SE, SS, Q, QS = ("passive_partnership_s_corp_income", "s_corp_income", "self_employment_income", "sstb_self_employment_income",
                       "qualified_business_income", "sstb_qualified_business_income")
CASES = {
    # passive amounts beside the total
    "all passive 1,000": dict(head={S: 1000, P: 1000}, main=400, change=200),
    "passive 1,500 above total 500": dict(head={S: 500, P: 1500}, main=100, change=100),
    "passive 2,500 above total 1,800": dict(head={S: 1800, P: 2500}, main=400, change=360),
    "opposite signs: total -500, passive 1,000": dict(head={S: -500, P: 1000}, main=0, change=0),
    "passive loss 1,500 below total -500, active 1,000": dict(head={S: -500, P: -1500}, main=0, change=400),
    "passive loss 500, total 1,500, active 2,000": dict(head={S: 1500, P: -500}, main=400, change=400),
    "wholly passive loss": dict(head={S: -1500, P: -1500}, main=0, change=0),
    # qualification flags
    "partnership flag off, SE 1,100": dict(head={S: 1000, P: 1000, SE: 1100, "partnership_s_corp_income_would_be_qualified": False}, main=400, change=400),
    "business not qualified, passive loss": dict(head={S: -2000, P: -2000, "business_is_qualified": False}, main=0, change=0),
    # 1,050 - 1,050 x .9235 x .0765 = 975.82 active. Before, the SSTB carried 1,050/2,050 of the 74.18: 1,012.01.
    "business not qualified, SSTB 1,050 beside passive 1,000": dict(head={SS: 1050, S: 1000, P: 1000, "business_is_qualified": False}, main=400, change=202.40),
    # deductions all go to active income
    "SE 1,050 with passive 300": dict(head={SE: 1050, S: 300, P: 300}, main=400, change=255.16),
    "SE 1,100 with passive 800": dict(head={SE: 1100, S: 800, P: 800}, main=400, change=400),
    # supplied amounts
    "QBI 1,000 supplied, no passive": dict(head={Q: 1000}, main=400, change=400),
    "QBI 1,000 supplied, passive 1,000, no S corp": dict(head={Q: 1000, P: 1000}, main=400, change=200),
    "QBI 1,000 supplied, passive 1,000, S corp 1,000": dict(head={Q: 1000, S: 1000, P: 1000}, main=400, change=200),
    "QBI 500 supplied, passive -500, S corp 500": dict(head={Q: 500, S: 500, P: -500}, main=100, change=400),
    "QBI 1,900 supplied, passive 900, no S corp": dict(head={Q: 1900, P: 900}, main=400, change=400),
    "SSTB QBI 1,000 supplied, no passive": dict(head={QS: 1000}, main=400, change=400),
    "SSTB QBI 1,000 supplied, S corp 500 passive": dict(head={QS: 1000, S: 500, P: 500}, main=400, change=400),
    "SSTB QBI 600 supplied, S corp 500 passive": dict(head={QS: 600, S: 500, P: 500}, main=400, change=220),
    "SSTB QBI 1,000 supplied, passive 1,000, no S corp": dict(head={QS: 1000, P: 1000}, main=400, change=200),
    "both supplied 600 and 600, passive 300, no S corp": dict(head={Q: 600, QS: 600, P: 300}, main=400, change=240),
    # units
    "dependent's passive loss and income ignored": dict(head={S: 900}, dependent={S: 5000, P: -5000}, main=180, change=180),
    "joint: head active 1,000, spouse passive 200": dict(head={S: 1000}, spouse={S: 200, P: 200}, main=400, change=400),
    "joint: head active 1,000, spouse active loss 200": dict(head={S: 1000}, spouse={S: -200}, main=160, change=160),
    "joint: head active 1,000, spouse passive loss 200": dict(head={S: 1000}, spouse={S: -200, P: -200}, main=160, change=400),
    "separate filer, 2027, active 1,030": dict(year=2027, status="SEPARATE", head={S: 1130, P: 100}, main=415, change=415),
    "separate filer, 2027, active 1,029.99": dict(year=2027, status="SEPARATE", head={S: 1129.99, P: 100}, main=415, change=226.00),
    "head of household, all passive": dict(status="HEAD_OF_HOUSEHOLD", head={S: 1000, P: 1000}, dependent={}, main=400, change=200),
    # the taxable income limit does not apply to the minimum
    "no taxable income, active 1,000": dict(head={S: 1000, "employment_income": 0}, main=400, change=400),
    "no taxable income, passive 1,000": dict(head={S: 1000, P: 1000, "employment_income": 0}, main=400, change=0),
    # 2025 has no minimum
    "2025, all passive": dict(year=2025, head={S: 1000, P: 1000}, main=200, change=200),
    # single precision: 999.99 of active rent beside 300,000 of passive income, over the phase-in range with no business wages
    "rent 999.99 beside passive 300,000": dict(head={"rental_income": 999.99, S: 300_000, P: 300_000}, main=400, change=0),
    "rent 999.99 beside passive 100,000, wages 300,000": dict(head={"rental_income": 999.99, S: 100_000, P: 100_000, "employment_income": 300_000}, main=400, change=0),
    # amounts entered for 2024 and asked for in 2026
    "2024 inputs, passive 50,000 of 50,000, wages 400,000": dict(entered=2024, head={S: 50_000, P: 50_000, "employment_income": 400_000}, main=400, change=0),
    "2024 inputs, passive loss 50,000 of 50,000": dict(entered=2024, head={S: -50_000, P: -50_000, "employment_income": 400_000}, main=0, change=0),
}
for case in CASES.values():
    case.setdefault("year", 2026)
    case.setdefault("status", "JOINT" if "spouse" in case else "SINGLE")


def situation(case):
    entered = case.get("entered", case["year"])
    people = {}
    for role in ("head", "spouse", "dependent"):
        if role in case:
            values = {"age": 10 if role == "dependent" else 40, **({"employment_income": 50_000} if role == "head" else {}), **case[role]}
            people[role] = {k: {entered: v} for k, v in values.items()}
    ids = list(people)
    out = {"people": people, "tax_units": {"t": {"members": ids, "filing_status": {case["year"]: case["status"]}}},
           "households": {"h": {"members": ids, "state_code": {case["year"]: "TX"}}}}
    for g in ("families", "spm_units"):
        out[g] = {g: {"members": ids}}
    out["marital_units"] = {"m": {"members": [i for i in ids if i != "dependent"]}, **({"d": {"members": ["dependent"]}} if "dependent" in ids else {})}
    return out
