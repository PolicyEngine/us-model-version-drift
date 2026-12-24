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
    "SPM_ID", "SPM_HEAD", "SPM_NUMPER", "SPM_WKXPNS", "SPM_CHILDCAREXPNS", "SPM_CAPWKCCXPNS",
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


def rules(wk, cc, earn):
    return {
        "a: min(work+care, E)": np.minimum(wk + cc, earn),
        "b: work + min(care, E)": wk + np.minimum(cc, earn),
        "d: max(work, min(work+care, E))": np.maximum(wk, np.minimum(wk + cc, earn)),
    }


def study(y, summary):
    p, u, picks = couples(load(y))
    wk, cc, cap = (u[c].to_numpy(float) for c in ("wk", "cc", "cap"))
    print("units whose members disagree on the capped amount:", int((u.same > 1).sum()), " heads per unit:", u.heads.value_counts().to_dict(),
          " units with the household reference person:", int((u.refs > 0).sum()))
    print("\nWork expense only (no child care) and work > 0:", int(((cc == 0) & (wk > 0)).sum()), "units; capped amount equals work in",
          int(((cc == 0) & (wk > 0) & (np.abs(cap - wk) <= 1)).sum()), "; capped amount below work in", int(((cc == 0) & (cap < wk - 1)).sum()))
    care = cc > 0
    print("Child care > 0:", int(care.sum()), "; capped = work + care:", int((care & (np.abs(cap - wk - cc) <= 1)).sum()),
          "; capped = work only:", int((care & (np.abs(cap - wk) <= 1)).sum()), "; capped below work:", int((care & (cap < wk - 1)).sum()),
          "; strictly between:", int((care & (cap > wk + 1) & (cap < wk + cc - 1)).sum()), "; above work + care:", int((cap > wk + cc + 1).sum()))

    earnings = {
        "PEARNVAL": p.PEARNVAL.to_numpy(float),
        "PEARNVAL floored": np.maximum(p.PEARNVAL.to_numpy(float), 0),
        "wages": p.WSAL_VAL.to_numpy(float),
        "positive parts": sum(np.maximum(p[c].to_numpy(float), 0) for c in ("WSAL_VAL", "SEMP_VAL", "FRSE_VAL")),
    }
    # Whose pay, alone or less the work expense, equals the amount Census kept?
    between = care & (cap > wk + 1) & (cap < wk + cc - 1)
    ids = u.index[between]
    held = p[p.SPM_ID.isin(ids)].copy()
    held["cap"], held["wk"] = held.SPM_CAPWKCCXPNS, held.SPM_WKXPNS
    held["is_cap"] = (held.PEARNVAL - held.cap).abs() <= 1
    held["is_care"] = (held.PEARNVAL - (held.cap - held.wk)).abs() <= 1
    g = held.groupby("SPM_ID")[["is_cap", "is_care"]].any()
    print("\nUnits between work and work + care:", len(ids), "; some member's pay equals the capped amount:", int(g.is_cap.sum()),
          "; some member's pay equals the capped amount less work:", int(g.is_care.sum()), "; neither:", int((~g.is_cap & ~g.is_care).sum()))

    table = []
    keep = {}
    for who, (first, spouse, partner) in picks.items():
        for couple in ("spouse only", "spouse or partner"):
            second = spouse if couple == "spouse only" else np.where(np.isnan(spouse), partner, spouse)
            # A spouse or partner has to be in the same SPM unit.
            unit = p.SPM_ID.to_numpy()
            has = ~np.isnan(second)
            inside = has.copy()
            inside[has] = unit[second[has].astype(int)] == u.index.to_numpy()[has]
            for label, pay in earnings.items():
                rows = first.to_numpy()
                known = ~np.isnan(rows)
                one = np.zeros(len(u))
                one[known] = pay[rows[known].astype(int)]
                two = np.zeros(len(u))
                two[inside] = pay[second[inside].astype(int)]
                low = np.where(inside, np.minimum(one, two), one)
                for rule, value in rules(wk, cc, low).items():
                    hit = np.abs(value - cap) <= 1
                    table.append({"reference": who, "couple": couple, "earnings": label, "rule": rule,
                                  "all": hit.mean(), "care>0": hit[care].mean(), "misses": int((~hit).sum())})
                    keep[(who, couple, label, rule)] = (value, one, two, inside, low)
    t = pd.DataFrame(table).sort_values("misses").reset_index(drop=True)
    print("\nBest fits:")
    print(t.head(14).to_string(float_format=lambda v: f"{v:.5f}"))
    print("\nEvery rule with the best way of picking people and earnings:")
    best = t.iloc[0]
    same = (t.reference == best.reference) & (t.couple == best.couple) & (t.earnings == best.earnings)
    print(t[same].to_string(float_format=lambda v: f"{v:.5f}"))

    value, one, two, inside, low = keep[(best.reference, best.couple, best.earnings, best.rule)]
    first, spouse, partner = picks[best.reference]
    married = inside & ~np.isnan(spouse)
    either = (wk > 0) | (cc > 0)
    groups = {
        "married, exactly one earner": married & ((one > 0) != (two > 0)),
        "  with child care": married & ((one > 0) != (two > 0)) & care,
        "married, two earners": married & (one > 0) & (two > 0),
        "  lower pay below work expense": married & (one > 0) & (two > 0) & (low < wk),
        "  cap binds (work <= pay < work+care)": married & (one > 0) & (two > 0) & (low >= wk) & (low < wk + cc),
        "married, no earner": married & (one <= 0) & (two <= 0),
        "partners, exactly one earner": inside & ~married & ((one > 0) != (two > 0)),
        "  with child care ": inside & ~married & ((one > 0) != (two > 0)) & care,
        "partners, two earners": inside & ~married & (one > 0) & (two > 0),
        "  lower pay below work + care": inside & ~married & (one > 0) & (two > 0) & (low < wk + cc),
        "partners, no earner": inside & ~married & (one <= 0) & (two <= 0),
        "single reference person, earner": ~inside & (one > 0),
        "  pay below work + care": ~inside & (one > 0) & (low < wk + cc),
        "single reference person, no earner": ~inside & (one <= 0),
        "  others in the unit have work expenses": ~inside & (one <= 0) & (wk > 0),
        "any self-employment loss among the two": (one < 0) | (two < 0),
        "all units": np.ones(len(u), bool),
    }
    rows = []
    for name, mask in groups.items():
        use = mask & either
        row = {"group": name, "units": int(use.sum())}
        for rule, other in rules(wk, cc, low).items():
            row[rule[0]] = float((np.abs(other - cap) <= 1)[use].mean()) if use.any() else None
        rows.append(row)
    table = pd.DataFrame(rows)
    print(f"\n20{y} ASEC (income year 20{y - 1}), share of SPM units with work or child care expenses matched within $1")
    print(table.to_string(float_format=lambda v: f"{v:.5f}"))

    miss = np.abs(value - cap) > 1
    show = u.assign(one=one, two=np.where(inside, two, np.nan), married=married, rule=value)[miss]
    print("\nTen misses of the best rule, with each unit's people:")
    people = p.set_index("SPM_ID")
    for unit in show.sample(min(10, len(show)), random_state=1).index:
        s = show.loc[unit]
        print(f"\nunit {unit}: work {s.wk:.0f}, care {s.cc:.0f}, Census {s.cap:.0f}, rule {s['rule']:.0f}, reference pay {s.one:.0f}, other pay {s.two}")
        print(people.loc[[unit], ["A_LINENO", "A_AGE", "PERRP", "SPM_HEAD", "A_SPOUSE", "PECOHAB", "PEPAR1", "PEPAR2", "WKSWORK", "WSAL_VAL", "SEMP_VAL", "FRSE_VAL", "PEARNVAL", "TAX_ID", "DEP_STAT"]].to_string(index=False))
    summary[f"20{y}"] = {"best": best.to_dict(), "groups": rows, "units": len(u), "misses": int(miss.sum())}


def main():
    summary = {"stamp": {"source": "Census public CPS ASEC person files", "files": [URL.format(y=y) for y in YEARS]}}
    for y in YEARS:
        print("=" * 100)
        study(y, summary)
    (OUT / "match.json").write_text(json.dumps(summary, indent=1, default=str))


main()
