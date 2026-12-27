"""On main: does the default -1, entered for the year, still read as 'not entered' in a monthly entry? Four long-term-care reports, one person."""
from policyengine_us import Simulation
REPORTS = ["medicaid_ltss_reported_gross_earned_income", "medicaid_ltss_reported_gross_unearned_income", "medicaid_ltss_reported_interest_income", "medicaid_ltss_reported_dividend_income"]
SHOW = ["medicaid_ltss_gross_earned_income", "medicaid_ltss_gross_unearned_income", "medicaid_ltss_interest_income", "medicaid_ltss_dividend_income", "medicaid_ltss_countable_income"]
for state in ("OH", "FL", "AZ", "TN"):
    for how, reports in {"blank": [], "one": REPORTS[:1], "all four": REPORTS}.items():
        a = {"age": {"2026": 80}, "employment_income": {"2026": 12000}, "social_security_retirement": {"2026": 18000}, "taxable_interest_income": {"2026": 1200}, "qualified_dividend_income": {"2026": 600}, **{r: {"2026": -1} for r in reports}}
        s = Simulation(situation={"people": {"a": a}, **{g: {"x": {"members": ["a"]}} for g in ("families", "marital_units", "tax_units", "spm_units")}, "households": {"h": {"members": ["a"], "state_code": {"2026": state}}}})
        row = []
        for name in [REPORTS[0], *SHOW]:
            try:
                row.append(f"{name} {float(s.calculate(name, '2026-06')[0]):.4f}")
            except Exception as error:
                row.append(f"{name} STOPS {type(error).__name__}: {str(error)[-100:]}")
        print("MARKER", state, how, "|", "; ".join(row), flush=True)
