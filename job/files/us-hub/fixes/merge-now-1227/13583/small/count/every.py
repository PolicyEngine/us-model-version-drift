"""The homes of the run, in one fixed order: the named ones, 900 ordinary ones, 2,400 with other adults at home."""
import random

import homes as H
import named


def homes():
    rnd, plain, wide = random.Random(135830), [], []
    while len(plain) < 900 or len(wide) < 2400:
        h = H.drawn(rnd)
        names = {p["name"] for p in h["people"]}
        extra = names & {"grandmother", "grandfather", "brother", "lodger"} or any(p["name"] == "partner" and p["spouse"] is None for p in h["people"]) or any(p["name"].startswith("grown") and p["role"] == "HEAD" for p in h["people"])
        h["block"] = "with other adults" if extra else "ordinary"
        block = wide if extra else plain
        if len(block) < (2400 if extra else 900):
            block.append(h)
    first = named.homes()
    for h in first:
        h["block"] = "named"
    return first + plain + wide
