"""Every whole cent around each power of two and 200,000 others: does whole_cents_stored_as give the lowest and the highest cent that is stored as the same number?"""
import random
import numpy as np
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_resources_eligible import entered_amount, whole_cents_stored_as
cents = set()
for k in range(-6, 23): cents |= {c for c in range(round(2.0**k * 100) - 150, round(2.0**k * 100) + 151) if c >= 0}
r = random.Random(5); cents |= {int(r.random() * 10 ** r.uniform(1, 8.7)) for _ in range(200000)}
cents = np.array(sorted(cents), dtype=np.int64); amount = (cents / 100).astype(np.float32); low, high = whole_cents_stored_as(amount)
near = np.arange(-60, 61); same = ((cents[:, None] + near) / 100).astype(np.float32) == amount[:, None]
want_low, want_high = cents + near[same.argmax(1)], cents + near[same.shape[1] - 1 - same[:, ::-1].argmax(1)]
edge = same[:, 0] | same[:, -1]  # steps too wide for the window
bad = ~edge & ((low != want_low) | (high != want_high)); print(len(cents), "cents,", int(edge.sum()), "left out, wrong bounds:", int(bad.sum()), [(int(c), float(a), float(x), float(y), int(u), int(v)) for c, a, x, y, u, v in zip(cents[bad][:5], amount[bad], low[bad], high[bad], want_low[bad], want_high[bad])])
one = ~edge & (want_low == want_high); got = entered_amount(amount); print("amounts that stand for one cent:", int(one.sum()), "not read as that cent:", int((np.abs(got[one] - cents[one] / 100) > 1e-9).sum()))
parts = np.array([5000.005859375, 4999.98828125, 0.333, 15000.0048828125, 1900.301], dtype=np.float32); print("parts of a cent:", entered_amount(parts).tolist(), *(x.tolist() for x in whole_cents_stored_as(parts)))
print("262,143.99 / 262,144 / 262,144.01 / 131,072 / 524,288:", *(x.tolist() for x in whole_cents_stored_as(np.array([262143.99, 262144, 262144.01, 131072, 524288], dtype=np.float32))))
