"""fee_draw.py : (1) a homeless blind child of 10 at the parent's wages where the model's SSI ends, with and without fees; (2) homeless people of 65 to 80 whose spouse of 60 has income, with an adult child. Money is a month."""
import random
ONE = {2019: 771, 2020: 783, 2021: 794, 2022: 841, 2023: 914, 2024: 943, 2025: 967, 2026: 994, 2027: 1029}
FEES = ((), ("mn_msa_uses_representative_payee",), ("mn_msa_has_guardian",), ("mn_msa_uses_representative_payee", "mn_msa_has_guardian"))
def children(year):
    return [dict(wages=4 * ONE[year] + 125 + more, fees=fees) for fees in FEES for more in (-20, 0, 1, 20, 60, 120, 240)] if year >= 2024 else []
def couples(year):
    rng = random.Random(f"13212 spouse {year}"); out = []
    for i in range(60):
        out.append(dict(age=rng.randint(65, 80), ss=rng.choice((0, rng.randint(1, 1250))), wages=rng.randint(200, 5000) if i % 2 else 0, pension=0 if i % 2 else rng.randint(100, 2500)))
    return out
