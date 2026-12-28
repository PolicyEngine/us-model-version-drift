"""Who lives with a working parent and children under 13 without being the parent of all of them, in the Census Bureau's Annual Social and Economic Supplements of 2023 to 2026. Prints counts only."""

import collections
import io
import time
import urllib.request
import zipfile

import pandas as pd

URL = "https://www2.census.gov/programs-surveys/cps/datasets/{}/march/asecpub{}csv.zip"
PERSON = "PH_SEQ A_LINENO A_AGE PEPAR1 PEPAR2 PEPAR1TYP PEPAR2TYP PECOHAB A_SPOUSE SPM_ID DEP_STAT WKSWORK WSAL_VAL SEMP_VAL A_ENRLW PEDISDRS PEDISEAR PEDISEYE PEDISOUT PEDISPHY PEDISREM MARSUPWT".split()
YEARS = (2023, 2024, 2025, 2026)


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


def count(d):
    d = d.copy()
    d["w"] = d.MARSUPWT / 100 / d.year.nunique()
    d["unit"] = d.year.astype("int64") * 10**9 + d.SPM_ID
    dis = [c for c in d.columns if c.startswith("PEDIS")]
    d["disabled"] = (d[dis] == 1).any(axis=1)
    d["idle"] = (d.WKSWORK == 0) & (d.WSAL_VAL <= 0) & (d.SEMP_VAL == 0) & (d.A_ENRLW != 1) & ~d.disabled
    d["works"] = d.WKSWORK > 0
    with_kids = d[d.A_AGE < 13].unit.unique()
    C = collections.defaultdict(lambda: [0, 0.0])

    def add(*key, w):
        C[key][0] += 1
        C[key][1] += w

    for _, g in d[d.unit.isin(with_kids)].groupby("unit"):
        rows = {(r.PH_SEQ, r.A_LINENO): r for r in g.itertuples()}
        parents = {k: {(r.PH_SEQ, x) for x in (r.PEPAR1, r.PEPAR2) if x > 0} for k, r in rows.items()}
        kids = [k for k, r in rows.items() if r.A_AGE < 13]
        w = float(max(rows[k].w for k in kids))
        for x, r in rows.items():
            if r.A_AGE < 18 or not r.idle:
                continue
            own = [k for k in kids if x in parents[k]]
            rest = [k for k in kids if x not in parents[k]]
            if not rest:
                continue
            others = set().union(*(parents[k] for k in rest)) & set(rows)
            if not others or not all((parents[k] & set(rows)) and all(rows[p].works for p in parents[k] & set(rows)) for k in rest):
                continue
            cohab = (r.PH_SEQ, r.PECOHAB) in others if r.PECOHAB > 0 else False
            spouse = (r.PH_SEQ, r.A_SPOUSE) in others if r.A_SPOUSE > 0 else False
            who = "unmarried partner" if cohab else "spouse" if spouse else "another adult"
            claimed = "claimed as a dependent" if r.DEP_STAT > 0 else "not claimed"
            if own:
                shared = all(parents[k] & others for k in own)
                kind = who + (" , own children are the partner's too" if cohab and shared else "")
                his, theirs = sum(rate(rows[k].A_AGE) for k in own), sum(rate(rows[k].A_AGE) for k in rest)
                side = "0 is nearer than all" if his > theirs + 0.01 else "all is nearer than 0" if theirs > his + 0.01 else "as far"
                ages = "own children the youngest" if max(rows[k].A_AGE for k in own) <= min(rows[k].A_AGE for k in rest) else "own children the oldest" if min(rows[k].A_AGE for k in own) >= max(rows[k].A_AGE for k in rest) else "mixed"
                size = f"{len(own)} of {len(kids)}" if len(kids) < 4 else "4 or more"
                for group in ("USA",):
                    add("PART", kind, claimed, "every", w=w)
                    add("PART", kind, claimed, side, w=w)
                    add("PART", kind, claimed, ages, w=w)
                    add("PART", kind, claimed, "own " + size, w=w)
                C[("DOLLARS A DAY OFF", kind, claimed, "all children paid")][0] += 1
                C[("DOLLARS A DAY OFF", kind, claimed, "all children paid")][1] += w * his
                C[("DOLLARS A DAY OFF", kind, claimed, "nothing paid")][0] += 1
                C[("DOLLARS A DAY OFF", kind, claimed, "nothing paid")][1] += w * theirs
            else:
                close = [k for k, q in rows.items() if x in parents[k] and r.A_AGE - q.A_AGE < 15]
                if close:
                    add("OWN CHILD LESS THAN 15 YEARS YOUNGER", who, claimed, f"{min(len(rest), 2)}{' or more' if len(rest) > 1 else ''} other children under 13", w=w)
        for k in kids:
            r = rows[k]
            for x, t in ((r.PEPAR1, getattr(r, "PEPAR1TYP", 0)), (r.PEPAR2, getattr(r, "PEPAR2TYP", 0))):
                s = rows.get((r.PH_SEQ, x))
                other = (parents[k] - {(r.PH_SEQ, x)}) & set(rows)
                if s is not None and t == 2 and s.idle and other and all(rows[p].works for p in other):
                    add("STEPPARENT WITHOUT WORK", "child under 13 with a working parent", "", "children", w=w)
    return C


def main():
    d = pd.concat([load(y) for y in YEARS], ignore_index=True)
    print("CENSUS columns", sorted(set(d.columns)), "missing", sorted(set(PERSON) - set(d.columns)), "persons", len(d), flush=True)
    C = count(d)
    for key in sorted(C):
        print("CENSUS", " | ".join(key), "|", C[key][0], "in the sample |", f"{C[key][1]:,.0f}", flush=True)


if __name__ == "__main__":
    main()
