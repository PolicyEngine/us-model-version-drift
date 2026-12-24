"""Compare candidate rules with SPM_CAPWKCCXPNS in the public CPS ASEC person files.

Downloads the March CSV zips from www2.census.gov, builds one row per SPM unit, and prints how
often each rule gives Census's capped work and child care expense to within $1.
"""

import json
import pathlib
import subprocess
import sys
import tempfile
import time
import zipfile

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"
OUT.mkdir(exist_ok=True)
YEARS = (24, 25, 26)
URL = "https://www2.census.gov/programs-surveys/cps/datasets/20{y}/march/asecpub{y}csv.zip"
COLUMNS = [
    "PH_SEQ", "A_LINENO", "A_AGE", "A_SPOUSE", "A_MARITL", "PECOHAB", "PERRP", "A_FAMREL", "PF_SEQ", "PEPAR1", "PEPAR2",
    "WSAL_VAL", "SEMP_VAL", "FRSE_VAL", "PEARNVAL", "ERN_VAL", "WKSWORK", "TAX_ID", "DEP_STAT",
    "SPM_ID", "SPM_HEAD", "SPM_WKXPNS", "SPM_CHILDCAREXPNS", "SPM_CAPWKCCXPNS",
]
pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 40)
pd.set_option("display.max_rows", 200)


def load(y):
    folder = pathlib.Path(tempfile.mkdtemp())
    target = folder / "asec.zip"
    for attempt in range(3):
        done = subprocess.run(["curl", "-sSf", "-m", "900", "-o", str(target), URL.format(y=y)], capture_output=True, text=True)
        if done.returncode == 0:
            break
        print("download failed:", done.stderr.strip(), flush=True)
        time.sleep(30)
    else:
        sys.exit("no file")
    with zipfile.ZipFile(target) as archive:
        name = next(n for n in archive.namelist() if n.lower().split("/")[-1].startswith("pppub"))
        with archive.open(name) as handle:
            header = pd.read_csv(handle, nrows=0).columns
        actual = {c.upper(): c for c in header}
        missing = [c for c in COLUMNS if c not in actual]
        if missing:
            print(f"20{y}: columns not in the file: {missing}")
        with archive.open(name) as handle:
            frame = pd.read_csv(handle, usecols=[actual[c] for c in COLUMNS if c in actual])
    frame.columns = [c.upper() for c in frame.columns]
    target.unlink()
    print(f"20{y}: {name}, {len(frame):,} persons, {frame.SPM_ID.nunique():,} SPM units", flush=True)
    return frame


def couples(p):
    """Earnings of the reference person and of the spouse or partner, for two ways to pick them."""
    p = p.reset_index(drop=True)
    p["row"] = np.arange(len(p))
    key = p.set_index(["PH_SEQ", "A_LINENO"]).row

    def other(line):
        index = pd.MultiIndex.from_arrays([p.PH_SEQ, line])
        found = key.reindex(index).to_numpy()
        return np.where(line.to_numpy() > 0, found, np.nan)

    p["spouse_row"] = other(p.A_SPOUSE)
    p["partner_row"] = other(p.PECOHAB)
    p["hh_ref"] = p.PERRP.isin([40, 41])
    p["spm_head"] = p.SPM_HEAD == 1
    units = p.groupby("SPM_ID").agg(
        wk=("SPM_WKXPNS", "first"), cc=("SPM_CHILDCAREXPNS", "first"), cap=("SPM_CAPWKCCXPNS", "first"),
        n=("SPM_ID", "size"), same=("SPM_CAPWKCCXPNS", "nunique"), heads=("spm_head", "sum"), refs=("hh_ref", "sum"),
    )
    picks = {}
    for name, flag in (("head", p.spm_head), ("ref", p.hh_ref)):
        first = p[flag].groupby("SPM_ID").row.first().reindex(units.index)
        if name == "ref":
            first = first.fillna(picks["head"][0])
        rows = first.to_numpy()
        ok = ~np.isnan(rows)
        spouse, partner = np.full(len(rows), np.nan), np.full(len(rows), np.nan)
        spouse[ok] = p.spouse_row.to_numpy()[rows[ok].astype(int)]
        partner[ok] = p.partner_row.to_numpy()[rows[ok].astype(int)]
        picks[name] = (first, spouse, partner)
    return p, units, picks


WEEKLY = {24: 33.405, 25: 34.9945, 26: 35.7}  # 85 percent of the median weekly work expense, technical document Table 5


def study(y, summary):
    p, u, picks = couples(load(y))
    wk, cc, cap = (u[c].to_numpy(float) for c in ("wk", "cc", "cap"))
    care, either = cc > 0, (wk > 0) | (cc > 0)
    paid = np.maximum(p.PEARNVAL.to_numpy(float), 0)
    own = WEEKLY[y] * np.clip(p.WKSWORK.to_numpy(float), 0, 52)
    net = np.maximum(paid - own, 0)
    unit = p.SPM_ID.to_numpy()

    def take(member, value, how):
        g = pd.Series(np.where(member, value, np.nan)).groupby(unit)
        count, low = g.count(), g.min()
        if how == "sum less top":
            low = g.sum() - g.max().fillna(0)
            low = low.where(count > 1, g.sum())
        return low.reindex(u.index).fillna(0).to_numpy(float)

    # Census's reference person and that person's spouse or partner.
    head = np.zeros(len(p), bool)
    first, spouse, partner = picks["head"]
    rows1 = first.to_numpy().astype(int)
    head[rows1] = True
    second = np.where(np.isnan(spouse), partner, spouse)
    has = ~np.isnan(second)
    inside = has.copy()
    inside[has] = unit[second[has].astype(int)] == u.index.to_numpy()[has]
    pair = head.copy()
    pair[second[inside].astype(int)] = True
    # The model's picks today, and with the spouse counted only where the reference person files the return.
    ref = p.hh_ref.to_numpy()
    filer = (p.DEP_STAT == 0).to_numpy()
    tax = p.TAX_ID.to_numpy()
    has_ref = np.isin(unit, unit[ref])
    partner_flag = p.PERRP.isin([43, 44, 46, 47]).to_numpy()

    def model(returns):
        other = np.isin(tax, returns) & filer & ~ref
        other_in_unit = np.isin(unit, unit[other])
        return np.where(has_ref, ref | other | (~other_in_unit & partner_flag), filer)

    today, fixed = model(tax[ref]), model(tax[ref & filer])
    low = take(pair, paid, "lowest")
    results = {
        "main": np.minimum(wk + cc, take(today, paid, "sum less top")),
        "b: work + min(care, pay)": wk + np.minimum(cc, low),
        "c/d: max(work, min(work + care, pay))": np.maximum(wk, np.minimum(wk + cc, low)),
        "Census pair, net pay": wk + np.minimum(cc, take(pair, net, "lowest")),
        "today's people, net pay, lowest": wk + np.minimum(cc, take(today, net, "lowest")),
        "today's people, net pay, sum less top": wk + np.minimum(cc, take(today, net, "sum less top")),
        "filer fix, net pay, sum less top": wk + np.minimum(cc, take(fixed, net, "sum less top")),
        "branch: filer fix, net pay, lowest": wk + np.minimum(cc, take(fixed, net, "lowest")),
    }
    hits = {name: np.abs(amount - cap) <= 1 for name, amount in results.items()}
    print(f"\n20{y} ASEC, income year 20{y - 1}. Matches within $1 of SPM_CAPWKCCXPNS")
    print(f"{'rule':45s} units with either expense ({either.sum():,})   units with child care ({care.sum():,})")
    for name, hit in hits.items():
        print(f"{name:45s} {hit[either].sum():>10,} {hit[either].mean():.5f} {hit[care].sum():>16,} {hit[care].mean():.5f}")
    for name, member in (("today", today), ("filer fix", fixed)):
        counts = pd.Series(member).groupby(unit).sum().reindex(u.index).to_numpy()
        print(f"people picked, {name}: {pd.Series(counts).value_counts().sort_index().to_dict()}; units where the picks are not Census's pair: "
              f"{int((pd.Series(member != pair).groupby(unit).any().reindex(u.index)).sum())}, with child care {int((pd.Series(member != pair).groupby(unit).any().reindex(u.index).to_numpy() & care).sum())}")

    two = np.zeros(len(u))
    two[inside] = paid[second[inside].astype(int)]
    one = paid[rows1]
    limit = take(pair, net, "lowest")
    binds = care & (limit < cc)
    groups = {
        "Couple, one paid": inside & ((one > 0) != (two > 0)),
        "Couple, one paid, child care": inside & ((one > 0) != (two > 0)) & care,
        "Couple, both paid": inside & (one > 0) & (two > 0),
        "Couple, both paid, care over the limit": inside & (one > 0) & (two > 0) & binds,
        "Couple, neither paid": inside & (one <= 0) & (two <= 0),
        "No spouse or partner, paid": ~inside & (one > 0),
        "No spouse or partner, paid, care over the limit": ~inside & (one > 0) & binds,
        "No spouse or partner, not paid": ~inside & (one <= 0),
        "Every unit with child care": care,
        "Every unit with a work or child care expense": either,
    }
    rows = []
    for name, mask in groups.items():
        use = mask & either
        rows.append({"group": name, "units": int(use.sum()), "main": int(hits["main"][use].sum()), "b": int(hits["b: work + min(care, pay)"][use].sum()),
                     "c/d": int(hits["c/d: max(work, min(work + care, pay))"][use].sum()), "branch": int(hits["branch: filer fix, net pay, lowest"][use].sum()),
                     "Census pair": int(hits["Census pair, net pay"][use].sum())})
    print(pd.DataFrame(rows).to_string(index=False))
    people = p.assign(own=np.round(own)).set_index("SPM_ID")
    miss = ~hits["branch: filer fix, net pay, lowest"]
    show = u.assign(rule=results["branch: filer fix, net pay, lowest"])[miss]
    print(f"\nEvery miss of the branch's rule: {int(miss.sum())}")
    for i in show.index[:12]:
        s = show.loc[i]
        print(f"\nunit {i}: work {s.wk:.0f}, care {s.cc:.0f}, Census {s.cap:.0f}, rule {s['rule']:.0f}")
        print(people.loc[[i], ["A_LINENO", "A_AGE", "PERRP", "SPM_HEAD", "A_SPOUSE", "PECOHAB", "PEPAR1", "PEPAR2", "WKSWORK", "own", "PEARNVAL", "TAX_ID", "DEP_STAT"]].to_string(index=False))
    summary[f"20{y}"] = {"units": len(u), "groups": rows, "fits": {n: [int(h[either].sum()), int(h[care].sum())] for n, h in hits.items()}}


def main():
    summary = {"stamp": {"weekly work expense": WEEKLY, "source": "Census public CPS ASEC person files", "files": [URL.format(y=y) for y in YEARS]}}
    for y in YEARS:
        print("=" * 100)
        study(y, summary)
    (OUT / "match_final.json").write_text(json.dumps(summary, indent=1, default=str))


main()
