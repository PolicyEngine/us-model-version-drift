"""The SSI and State Supplement amounts that the comments of the new EAEDC tests give, May 2026."""
from policyengine_us import Simulation

FALSE, TRUE = {"2026-05": False}, {"2026-05": True}


def pair(a, b, married):
    s = {"people": {"a": a, "b": b}, "households": {"h": {"members": ["a", "b"], "state_code": {"2026": "MA"}}}}
    for unit in ("tax_units", "spm_units", "families"):
        s[unit] = {"u": {"members": ["a", "b"]}}
    s["marital_units"] = {"m": {"members": ["a", "b"]}} if married else {"m": {"members": ["a"]}, "n": {"members": ["b"]}}
    sim = Simulation(situation=s)
    return [round(float(sim.calculate(v, "2026-05")[1]), 2) for v in ("ssi", "ma_state_supplement")]


elder = {"age": {"2026": 70}, "is_ssi_eligible": FALSE}
guardian = {"age": {"2026": 40}, "is_ssi_eligible": FALSE}
retired = lambda amount: {"age": {"2026": 70}, "is_ssi_eligible": TRUE, "social_security_retirement": {"2026": amount}}
brother = lambda wages, blind: {"age": {"2026": 30}, "is_ssi_eligible": TRUE, "is_disabled": {"2026": True}, "is_blind": {"2026": blind},
                                "is_tax_unit_dependent": {"2026": True}, "employment_income_before_lsr": {"2026": wages}}
print("ssi, supplement: 455.50 expected", pair(elder, retired(7_200), True))
print("ssi, supplement: 414 expected", pair(guardian, retired(7_200), True))
print("ssi, supplement: 0 and 92.82 expected", pair(guardian, retired(12_600), True))
print("ssi, supplement: 0 and 0 expected", pair(elder, retired(24_000), True))
print("ssi, supplement: 236.50 expected", pair(guardian, brother(19_200, False), False))
print("ssi, supplement: 0 and 86.24 expected", pair(guardian, brother(26_400, True), False))
