"""Homes in which a parent A claims a child, and another adult B at home, not A's spouse, has a child Y under 19.

Is Y also A's child, or is A's further own child a grown child at home who files alone? Census Bureau, Current Population
Survey, Annual Social and Economic Supplement, March 2023 to 2026. Prints counts only.

SHARED: A and B, not married to each other, are both Y's parents, and A has another child under 19.
AUNT: Y isn't A's child, B isn't either, and A has a grown child of 19 or more at home on a return of their own.
GRANDPARENT: Y isn't A's child, and B is A's grown child on a return of their own.
A 'possible grown child' is anybody of 19 or more on another return at home who is at least GAP years younger than A.
"""
import io
import time
import urllib.request
import zipfile

import pandas as pd

URL = "https://www2.census.gov/programs-surveys/cps/datasets/{}/march/asecpub{}csv.zip"
COLS = "PH_SEQ A_LINENO A_AGE A_SPOUSE PEPAR1 PEPAR2 PECOHAB TAX_ID PRCITSHP PTOTVAL MARSUPWT".split()
YEARS = (2023, 2024, 2025, 2026)
GAPS = (12, 14, 15, 16, 18)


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
    d = pd.read_csv(z.open(name), usecols=lambda c: c in COLS)
    d["year"] = year
    return d


d = pd.concat([load(y) for y in YEARS], ignore_index=True)
d["w"] = d.MARSUPWT / 100 / len(YEARS)
d["hh"] = d.year * 10**6 + d.PH_SEQ
print("COLUMNS", list(d.columns), "PERSONS", len(d), "WEIGHTED", int(d.w.sum()), flush=True)
C = {}


def count(group, kind, home, w):
    k = C.setdefault((group, kind), {})
    k[home] = max(k.get(home, 0), w)


size = d.groupby("hh").A_AGE.agg(["size", "min"])
keep = size[(size["size"] >= 4) & (size["min"] < 19)].index
for hh, g in d[d.hh.isin(keep)].groupby("hh"):
    p = {r.A_LINENO: r for r in g.itertuples()}
    parents = {n: {x for x in (r.PEPAR1, r.PEPAR2) if x > 0 and x in p} for n, r in p.items()}
    own = {n: {c for c in p if n in parents[c]} for n in p}
    for a, A in p.items():
        young = {c for c in own[a] if p[c].A_AGE < 19}
        if A.A_AGE < 18 or not young:
            continue
        for b, B in p.items():
            if b == a or B.A_AGE < 15 or A.A_SPOUSE == b or B.TAX_ID == A.TAX_ID:
                continue
            ys = {c for c in own[b] if p[c].A_AGE < 19 and c != a}
            # A married couple's child names both parents, so it isn't partly named.
            ys = {c for c in ys if not any(x != b and p[x].A_SPOUSE == b for x in parents[c])}
            if not ys:
                continue
            shared = ys & own[a]
            grown_own = {c for c in own[a] if p[c].A_AGE >= 19 and p[c].TAX_ID != A.TAX_ID}
            only = young - own[b]
            if shared and not only:
                on_b = len(shared) - 1  # each parent claims at least one of the shared children
            else:
                on_b = len(shared)
            if on_b > 0:
                kind = "SHARED"
            elif not shared and only and b in own[a] and B.A_AGE >= 19:
                kind = "GRANDPARENT"
            elif not shared and only and b not in own[a] and grown_own:
                kind = "AUNT"
            else:
                continue
            tax = any(p[c].TAX_ID == A.TAX_ID for c in young) and any(p[c].TAX_ID == B.TAX_ID for c in ys)
            mixed = any(p[c].PRCITSHP == 5 for c in young) and any(p[c].PRCITSHP != 5 for c in ys)
            parent_not_citizen = A.PRCITSHP == 5
            groups = ["all homes"]
            groups += ["A's child under 19 isn't a citizen, B's is"] * mixed
            groups += ["A isn't a citizen"] * parent_not_citizen
            groups += ["A's own income under $7,000"] * (A.PTOTVAL < 7000)
            groups += ["returns as the Census Bureau assigns them: a child of A's on A's, one of B's on B's"] * tax
            groups += ["these returns, A's own income under $7,000"] * (tax and A.PTOTVAL < 7000)
            for group in groups:
                count(group, kind, hh, A.w)
                if kind == "SHARED":
                    count(group, "SHARED, A has a child who isn't B's" if only else "SHARED, all children are both's", hh, A.w)
                    if ys - own[a]:
                        count(group, "SHARED, B also has a child under 19 who isn't A's", hh, A.w)
                for gap in GAPS:
                    others = {n for n, x in p.items() if n != a and x.A_AGE >= 19 and x.TAX_ID != A.TAX_ID and A.A_SPOUSE != n and A.A_AGE - x.A_AGE >= gap}
                    surplus = on_b + len(grown_own)
                    if kind == "SHARED":
                        if b in others and len(others) == 1:
                            where = "B is the only possible grown child"
                        elif others - {b}:
                            where = "somebody else is a possible grown child"
                        else:
                            where = "nobody is a possible grown child"
                        count(group, f"gap {gap}: SHARED, {where}", hh, A.w)
                        kept = surplus > len(others)
                        count(group, f"gap {gap}: SHARED, count {'above' if kept else 'not above'} the possible grown children", hh, A.w)
                    else:
                        kept = surplus > len(others)
                        count(group, f"gap {gap}: {kind}, count {'above' if kept else 'not above'} the possible grown children", hh, A.w)

for group in dict.fromkeys(k[0] for k in C):
    print("GROUP", group, flush=True)
    for name in sorted(k[1] for k in C if k[0] == group):
        v = C[group, name]
        print("   ", name, "|", len(v), "|", int(sum(v.values())))
