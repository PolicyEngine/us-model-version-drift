"""The rule for a parent by the count of own children, tried on real family structures: the Census Bureau's Annual Social and Economic Supplements of 2023 to 2026. Prints counts only.

A home here: one SPM unit with children under 13, all in care, and at least one adult without work, study or disability. The children name their working parents. Nobody's ID shows the adults without work, but everybody's count of own children is entered.
By law a child is paid for if all its parents at home work. Each rule pays for all children or for none.
"""

import collections
import io
import time
import urllib.request
import zipfile

import pandas as pd

URL = "https://www2.census.gov/programs-surveys/cps/datasets/{}/march/asecpub{}csv.zip"
PERSON = "PH_SEQ A_LINENO A_AGE PEPAR1 PEPAR2 PECOHAB SPM_ID DEP_STAT WKSWORK WSAL_VAL SEMP_VAL A_ENRLW PEDISDRS PEDISEAR PEDISEYE PEDISOUT PEDISPHY PEDISREM MARSUPWT".split()
YEARS = (2023, 2024, 2025, 2026)
RULES = ("main", "earlier", "gap 15", "gap 12", "gap 10", "gap 8", "gap 5", "gap 1", "gap 15 or a dependent", "gap 10, at least half")


def load(year):
    for _ in range(4):
        try:
            q = urllib.request.Request(URL.format(year, str(year)[2:]), headers={"User-Agent": "Mozilla/5.0"})
            z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(q, timeout=300).read()))
            break
        except Exception as e:
            err = e
            time.sleep(15)
    else:
        raise err
    name = [n for n in z.namelist() if n.lower().split("/")[-1].startswith("pppub")][0]
    d = pd.read_csv(z.open(name), usecols=lambda c: c in PERSON)
    d["year"] = year
    return d


def rate(age):
    """The daily rate of a Developing center for full-time care."""
    return 98.65 if age < 3 else 63.00 if age < 5 else 36.74


def by_count(rule, x, own, home, kids, open_kids):
    """Does the count show x as a parent of a child in care? home: line to (age, filer)."""
    if own <= 0 or not open_kids:
        return False
    age = home[x][0]
    others = [m for m in home if m != x]
    young = [m for m in others if age - home[m][0] >= 15]
    outside = [m for m in young if m not in kids]
    if rule == "main":
        return own >= len(young)
    earlier = own >= len(young) and own > len(outside)
    if rule == "earlier":
        return earlier
    gap = int(rule.split()[1].strip(","))
    possible = [m for m in others if m not in kids and (age - home[m][0] >= gap or ("dependent" in rule and age > home[m][0] and not home[m][1]))]
    half = "half" not in rule or 2 * (own - len(possible)) >= len(open_kids)
    return earlier or (own > len(possible) and half)


def main():
    d = pd.concat([load(y) for y in YEARS], ignore_index=True)
    print("CENSUS persons", len(d), "missing columns", sorted(set(PERSON) - set(d.columns)), flush=True)
    d["w"] = d.MARSUPWT / 100 / len(YEARS)
    d["hh"] = d.year.astype("int64") * 10**6 + d.PH_SEQ
    dis = [c for c in d.columns if c.startswith("PEDIS")]
    d["idle"] = (d.A_AGE >= 18) & (d.WKSWORK == 0) & (d.WSAL_VAL <= 0) & (d.SEMP_VAL == 0) & (d.A_ENRLW != 1) & ~(d[dis] == 1).any(axis=1)
    T = collections.defaultdict(lambda: [0, 0.0, 0.0])
    gaps = collections.defaultdict(lambda: [0, 0.0])
    for _, g in d[d.hh.isin(d[d.A_AGE < 13].hh.unique())].groupby("hh"):
        rows = {r.A_LINENO: r for r in g.itertuples()}
        home = {x: (r.A_AGE, not r.DEP_STAT > 0) for x, r in rows.items()}
        parents = {x: {p for p in (r.PEPAR1, r.PEPAR2) if p in rows} for x, r in rows.items()}
        for unit in g.SPM_ID.unique():
            kids = [x for x, r in rows.items() if r.SPM_ID == unit and r.A_AGE < 13]
            idle = [x for x, r in rows.items() if r.SPM_ID == unit and r.idle]
            if not kids or not idle:
                continue
            named = {k: {p for p in parents[k] if rows[p].WKSWORK > 0} for k in kids}
            if not any(named.values()):
                continue
            w = float(max(rows[k].w for k in kids))
            open_kids = [k for k in kids if len(named[k]) < 2]
            total = sum(rate(rows[k].A_AGE) for k in kids)
            law = sum(rate(rows[k].A_AGE) for k in kids if not parents[k] & set(idle))
            own = {x: sum(x in p for p in parents.values()) for x in idle}
            nameless = any(not n for n in named.values())
            filers = nameless and any(home[x][1] for x in idle)
            paid = {}
            for rule in RULES:
                counted = [x for x in idle if by_count(rule, x, own[x], home, kids, open_kids) and not (rule == "main" and nameless)]
                paid[rule] = 0.0 if counted or filers else total
            kind = "right on main" if abs(paid["main"] - law) < 0.01 else "wrong on main"
            size = "one child" if len(kids) == 1 else "two or more children"
            T[("HOMES", "", size, kind)][0] += 1
            T[("HOMES", "", size, kind)][1] += w
            for base, rules in (("main", RULES[1:]), ("earlier", RULES[2:])):
                for rule in rules:
                    gain = abs(paid[base] - law) - abs(paid[rule] - law)
                    if abs(paid[base] - paid[rule]) > 0.01:
                        side = "nearer" if gain > 0.01 else "further" if gain < -0.01 else "as far"
                        for key in ((base + " to " + rule, size, side), (base + " to " + rule, "every", side)):
                            t = T[("RULE", *key)]
                            t[0] += 1
                            t[1] += w
                            t[2] += w * abs(gain)
            for x in idle:
                for m in rows:
                    if x in parents[m] and m not in kids and home[x][0] - home[m][0] < 15:
                        gap = home[x][0] - home[m][0]
                        key = ("10 to 14" if gap >= 10 else "5 to 9" if gap >= 5 else "under 5", "a filer" if home[m][1] else "a dependent", "named by a child in care" if any(m in n for n in named.values()) else "not named")
                        gaps[key][0] += 1
                        gaps[key][1] += w
                if rows[x].PECOHAB in {p for n in named.values() for p in n}:
                    gap = home[x][0] - home[rows[x].PECOHAB][0]
                    key = ("PARTNER", "15 or more younger" if gap >= 15 else "10 to 14 younger" if gap >= 10 else "less than 10 younger, or older")
                    gaps[key][0] += 1
                    gaps[key][1] += w
    for key in sorted(T):
        n, w, dollars = T[key]
        print("CENSUS", " | ".join(key), f"| {n} in the sample | {w:,.0f} homes | {dollars:,.0f} dollars a day", flush=True)
    for key in sorted(gaps):
        print("CENSUS own child outside care, years younger" if len(key) == 3 else "CENSUS", " | ".join(key), f"| {gaps[key][0]} in the sample | {gaps[key][1]:,.0f}", flush=True)


if __name__ == "__main__":
    main()
