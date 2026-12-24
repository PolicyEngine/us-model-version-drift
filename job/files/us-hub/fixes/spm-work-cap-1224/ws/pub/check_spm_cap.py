"""Rebuild SPM_CAPWKCCXPNS in the public CPS ASEC person files."""
import io, urllib.request, zipfile
import numpy as np, pandas as pd

WEEKLY = {24: 33.405, 25: 34.9945, 26: 35.70}  # 85% of the median weekly work expense for the income year
USE = """PH_SEQ A_LINENO A_SPOUSE PECOHAB WKSWORK PEARNVAL SPM_ID SPM_HEAD
SPM_WKXPNS SPM_CHILDCAREXPNS SPM_CAPWKCCXPNS""".split()

for y, weekly in WEEKLY.items():
    url = f"https://www2.census.gov/programs-surveys/cps/datasets/20{y}/march/asecpub{y}csv.zip"
    with zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(url).read())) as z:
        name = next(n for n in z.namelist() if "pppub" in n.lower())
        p = pd.read_csv(z.open(name), usecols=lambda c: c.upper() in USE).rename(columns=str.upper)
    p["pay"] = p.PEARNVAL.clip(lower=0)
    p["net"] = (p.pay - weekly * p.WKSWORK).clip(lower=0)
    # SPM_HEAD's spouse, or unmarried partner if there is no spouse, in the same SPM unit.
    head = p[p.SPM_HEAD == 1].copy()
    head["other"] = np.where(head.A_SPOUSE > 0, head.A_SPOUSE, head.PECOHAB)
    other = p[["PH_SEQ", "A_LINENO", "SPM_ID", "pay", "net"]].rename(columns={"A_LINENO": "other"})
    u = head.merge(other, on=["PH_SEQ", "other", "SPM_ID"], how="left", suffixes=("", "_other"))
    pay, net = u[["pay", "pay_other"]].min(axis=1), u[["net", "net_other"]].min(axis=1)
    work, care, census = u.SPM_WKXPNS, u.SPM_CHILDCAREXPNS, u.SPM_CAPWKCCXPNS
    rules = {
        "min(work + care, lower pay)": np.minimum(work + care, pay),
        "work + min(care, lower pay)": work + np.minimum(care, pay),
        "work + min(care, lower pay - own work expense)": work + np.minimum(care, net),
    }
    for rule, value in rules.items():
        hit = (value - census).abs() <= 1
        print(f"20{y} {rule:48s} either expense: {hit[work + care > 0].sum():,} of {(work + care > 0).sum():,}"
              f"   child care: {hit[care > 0].sum():,} of {(care > 0).sum():,}")
