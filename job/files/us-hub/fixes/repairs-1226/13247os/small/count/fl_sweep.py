"""fl_sweep.py <tree>: the function that rounds a counted share, against whole-number arithmetic, for made-up yearly and monthly amounts in cents."""
import os, sys
import numpy as np
sys.path[:0] = [os.environ["COREPATH"], sys.argv[1]]
os.chdir(sys.argv[1])
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import ROUND_TO_CENTS, KEEP_CENTS, DROP_CENTS, counted_part, entered_amount

every = np.arange(1, 6_553_600)
got = entered_amount((every / 100).astype(np.float32) / 12)
print("every whole cent up to $65,536 a year: entries not found again", int((np.round(got * 1200, 4) != every).sum()), flush=True)
every = np.arange(1, 1_638_400)
got = entered_amount((every / 100).astype(np.float32))
print("every whole cent up to $16,384 a month: entries not found again", int((np.round(got * 100, 4) != every).sum()), flush=True)
R = np.random.default_rng(13283)
N = 400_000
shares = [(k, n, "income") for n in range(2, 13) for k in range(1, n)] + [(n * n - u * u, n * n, "costs") for n in range(2, 13) for u in (1, 2) if u < n]
totals = {}
for top in (65_536, 131_072):
    for a, b, kind in shares:
        cents = R.integers(1, top * 100, N)
        stored = (cents / 100).astype(np.float32) / 12
        assert stored.dtype == np.float32
        if kind == "income":
            share = np.full(N, a / b, dtype=np.float32)
        else:  # as the model works out the share of costs
            n = round(b ** 0.5); u = round((b - a) ** 0.5)
            one = np.float32((n - u) / n)
            share = np.full(N, np.float32(1 - np.float64(u * (1 - one)) / n), dtype=np.float32)
        lawful = (2 * cents * a + 12 * b) // (24 * b)
        got = np.round(counted_part(stored, share, np.full(N, ROUND_TO_CENTS)).astype(np.float64) * 100)
        tenth = np.floor(np.round((stored * share).astype(np.float64) * 100, 1) + 0.5)
        half = (2 * cents * a) % (24 * b) == 12 * b
        t = totals.setdefault((top, kind), [0, 0, 0, 0, 0])
        for i, x in enumerate((N, (got != lawful).sum(), (tenth != lawful).sum(), half.sum(), (half & (got != lawful)).sum())):
            t[i] += int(x)
        same = counted_part(stored, share, np.full(N, DROP_CENTS))
        assert np.array_equal(same, stored * share) and same.dtype == np.float32
        month = R.integers(1, top * 100 // 12, N)
        whole = (month / 100).astype(np.float32)
        t2 = totals.setdefault((top, kind + ", entered by month"), [0, 0, 0, 0, 0])
        lawful = (2 * month * a + b) // (2 * b)
        got = np.round(counted_part(whole, share, np.full(N, ROUND_TO_CENTS)).astype(np.float64) * 100)
        tenth = np.floor(np.round((whole * share).astype(np.float64) * 100, 1) + 0.5)
        half = (2 * month * a) % (2 * b) == b
        for i, x in enumerate((N, (got != lawful).sum(), (tenth != lawful).sum(), half.sum(), (half & (got != lawful)).sum())):
            t2[i] += int(x)
for key, t in totals.items():
    print(f"amounts up to ${key[0]:,} a year, {key[1]}: {t[0]:,} amounts, wrong cent now {t[1]:,}, wrong cent with a tenth first {t[2]:,}, exactly half a cent {t[3]:,}, of them wrong now {t[4]:,}", flush=True)
