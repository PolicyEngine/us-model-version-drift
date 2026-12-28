"""Homes with a child under 13 whose parent is a dependent on somebody else's tax return, and another adult of the home with a return of their own: is that adult the child's second parent or somebody else? Census Bureau, Annual Social and Economic Supplements of 2023 to 2026. Prints counts only."""

import io
import time
import urllib.request
import zipfile

import pandas as pd

URL = "https://www2.census.gov/programs-surveys/cps/datasets/{}/march/asecpub{}csv.zip"
DIS = "PEDISDRS PEDISEAR PEDISEYE PEDISOUT PEDISPHY PEDISREM".split()
PERSON = (
    "PH_SEQ A_LINENO A_AGE A_SPOUSE PECOHAB PEPAR1 PEPAR2 SPM_ID TAX_ID DEP_STAT WKSWORK HRSWK "
    "WSAL_VAL SEMP_VAL FRSE_VAL A_HSCOL A_FTPT PTOTVAL MARSUPWT SPM_CHILDCAREXPNS"
).split() + DIS
YEARS = (2023, 2024, 2025, 2026)


def load(year):
    for _ in range(4):
        try:
            q = urllib.request.Request(
                URL.format(year, str(year)[2:]), headers={"User-Agent": "Mozilla/5.0"}
            )
            z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(q, timeout=300).read()))
            break
        except Exception as e:
            err = e
            time.sleep(15)
    else:
        raise err

    def part(start, cols):
        name = [n for n in z.namelist() if n.lower().split("/")[-1].startswith(start)][0]
        return pd.read_csv(z.open(name), usecols=lambda c: c in cols)

    d = part("pppub", PERSON).merge(
        part("hhpub", ["H_SEQ", "GESTFIPS"]).rename(columns={"H_SEQ": "PH_SEQ"}), on="PH_SEQ"
    )
    d["year"] = year
    return d


d = pd.concat([load(y) for y in YEARS], ignore_index=True)
d["w"] = d.MARSUPWT / 100 / len(YEARS)
d["hh"] = d.year * 10**6 + d.PH_SEQ
print("MISSING", [c for c in PERSON if c not in d.columns], "PERSONS", len(d), "WEIGHTED", int(d.w.sum()), flush=True)
d["disabled"] = (d[[c for c in DIS if c in d.columns]] == 1).any(axis=1)
d["works"] = (d.WKSWORK > 0) | (d.WSAL_VAL > 0) | (d.SEMP_VAL != 0) | (d.FRSE_VAL != 0)
d["student"] = d.A_HSCOL.isin([1, 2]) & (d.A_FTPT == 1)
C = {}


def state(x):
    if x.works and not (0 < x.HRSWK <= 20):
        return "works more than 20 hours"
    if x.works:
        return "works up to 20 hours"
    return "studies" if x.student else "idle, disabled" if x.disabled else "idle"


for hh, g in d[d.hh.isin(d[d.A_AGE < 13].hh.unique())].groupby("hh"):
    p = {r.A_LINENO: r for r in g.itertuples()}
    adults = [r for r in p.values() if r.A_AGE >= 18]
    found = {}
    for c in p.values():
        if c.A_AGE >= 13:
            continue
        own = {x for x in (c.PEPAR1, c.PEPAR2) if x > 0 and x in p}
        for m in own:
            M = p[m]
            if M.A_AGE < 18 or not M.DEP_STAT > 0 or (M.A_SPOUSE > 0 and M.A_SPOUSE in p):
                continue
            found[("any other adult or none", "the parent is " + state(M), "second parent at home" if len(own) == 2 else "one parent at home")] = M
            for X in adults:
                x = X.A_LINENO
                if x == m or X.SPM_ID != M.SPM_ID or X.TAX_ID == M.TAX_ID or X.DEP_STAT > 0 or x == M.DEP_STAT:
                    continue
                s = state(X)
                if x in own:
                    who = "second parent"
                elif len(own) == 1:
                    who = "somebody else"
                else:
                    continue
                gap = X.A_AGE - M.A_AGE
                age = "within 15 years" if abs(gap) < 15 else "15 or more older" if gap > 0 else "15 or more younger"
                kinds = [("all ages", True), (age, True)]
                partner = X.PECOHAB == m or M.PECOHAB == x if "PECOHAB" in d.columns else False
                minor = any(r.A_AGE < 18 and x in (r.PEPAR1, r.PEPAR2) for r in p.values())
                for k, _ in kinds:
                    for more in ("", ", one other adult") if len(adults) == 3 else ("",):
                        found[(s, k + more, who)] = M
                        found[("any activity", k + more, who)] = M
                        if who == "somebody else" and not minor:
                            found[(s, k + more, "somebody else without a child here")] = M
                        if who == "somebody else" and partner:
                            found[(s, k + more, "somebody else, the parent's partner")] = M
    if not found:
        continue
    w = float(max(r.w for r in p.values() if r.A_AGE < 13))
    cost = float(g.SPM_CHILDCAREXPNS.max()) > 0 if "SPM_CHILDCAREXPNS" in g else False
    for key, M in found.items():
        for group, ok in (
            ("all", True),
            ("parent under $57,000", M.PTOTVAL < 57000),
            ("pays for child care", cost),
            ("under $57,000 and pays for child care", cost and M.PTOTVAL < 57000),
            ("Hawaii", g.GESTFIPS.iloc[0] == 15),
        ):
            if ok:
                k = C.setdefault((group, *key), [0, 0.0])
                k[0] += 1
                k[1] += w
for k in sorted(C):
    print("COUNT", " | ".join(k), "|", C[k][0], "|", int(C[k][1]), flush=True)
for k in sorted({k[:3] for k in C}):
    a, b = C.get((*k, "somebody else"), [0, 0]), C.get((*k, "second parent"), [0, 0])
    e = C.get((*k, "somebody else without a child here"), [0, 0])
    if b[0]:
        print("RATIO", " | ".join(k), f"| somebody else to second parent {a[0]} to {b[0]} = {a[0]/b[0]:.2f}, weighted {a[1]/b[1]:.2f}; without a child here {e[0]/b[0]:.2f}, weighted {e[1]/b[1]:.2f}")
