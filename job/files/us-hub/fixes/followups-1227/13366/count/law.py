"""The lawful amount of one mother, worked out apart from the model.
Months: 7 CFR 246.7(g)(1)(ii), from the month in which the pregnancy ended through the sixth month after it; before it she was pregnant.
Income: 185% of the poverty guideline, rounded up; the 2025 guideline through June 2026 and the 2026 one from July.
Package: (2018 cost - 11) x CPI-U of the month / 247.867 + the $48 cash-value benefit."""
import math

CPI = [325.252, 326.785, 330.213, 333.020, 335.123, 333.952, 333.918, 334.980, 336.940, 337.511, 336.040, 336.040]
POST = [(32.27 - 11) * c / 247.867 + 48 for c in CPI]
PREG = [(39.12 - 11) * c / 247.867 + 48 for c in CPI]


def since(m, k):
    return (2026 - m["end"][0]) * 12 + k - m["end"][1]


def limit(size, k):
    first, more = (15650, 5500) if k <= 6 else (15960, 5680)
    return math.ceil(round((first + more * (size - 1)) * 1.85, 6))


def months(h, m, pregnancy):
    out = []
    for k in range(1, 13):
        size = len(h["mothers"]) + (h["child"] is not None) + (h["infant"] is not None and not (h["state"] == "GA" and k in h["foster"]))
        s = since(m, k)
        if pregnancy:
            size += sum(since(o, k) < 0 for o in h["mothers"])
        ok = sum(o["wages"] for o in h["mothers"]) <= limit(size, k) and k in m["months"]
        out.append((POST[k - 1] if 0 <= s <= 6 else PREG[k - 1] if s < 0 and pregnancy else 0) if ok else 0)
    return out


def home(h, pregnancy):
    return sum(sum(months(h, m, pregnancy)) for m in h["mothers"])
