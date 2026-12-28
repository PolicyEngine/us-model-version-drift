"""The homes of the run, in one fixed order: the named ones, 900 ordinary ones, 2,400 with other adults at home, 300 with the father of a brother or sister, 700 less common shapes."""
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
    mixed = [H.blended(rnd) for _ in range(300)]
    for h in mixed:
        h["block"] = "father of a brother or sister"
    rare = []
    while len(rare) < 700:
        h = H.wide(rnd)
        if len(h["people"]) <= 12:
            h["block"] = "less common shapes"
            rare.append(h)
    first = named.homes()
    for h in first:
        h["block"] = "named"
    return first + plain + wide + mixed + rare
