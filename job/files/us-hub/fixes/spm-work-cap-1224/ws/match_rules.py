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


def rules(wk, cc, low, net):
    """low: the lower earner's pay. net: the lowest pay less that person's own work expense."""
    return {
        "a: min(work+care, pay)": np.minimum(wk + cc, low),
        "b: work + min(care, pay)": wk + np.minimum(cc, np.maximum(low, 0)),
        "d: max(work, min(work+care, pay))": np.maximum(wk, np.minimum(wk + cc, low)),
        "e: work + min(care, pay - own work)": wk + np.minimum(cc, np.maximum(net, 0)),
    }


def lowest(p, units, member, value):
    """The smallest value among the chosen members of each unit, and how many were chosen."""
    chosen = p[member].assign(value=value[member])
    return chosen.groupby("SPM_ID").value.min().reindex(units.index).fillna(0).to_numpy(float)


def study(y, summary):
    p, u, picks = couples(load(y))
    wk, cc, cap = (u[c].to_numpy(float) for c in ("wk", "cc", "cap"))
    care, either = cc > 0, (wk > 0) | (cc > 0)
    pay = p.PEARNVAL.to_numpy(float)
    paid = np.maximum(pay, 0)
    adult, weeks = p.A_AGE.to_numpy() >= 18, np.clip(p.WKSWORK.to_numpy(float), 0, 52)
    unit = p.SPM_ID.to_numpy()

    print("\nSPM_WKXPNS rebuilt from each adult's weeks worked, share of units within $1:")
    own = {}
    for name, use in (("any weeks", adult), ("weeks, positive pay", adult & (pay > 0)), ("weeks, pay not zero", adult & (pay != 0)),
                      ("weeks, all ages", np.ones(len(p), bool)), ("weeks, positive wages or self-employment", adult & ((p.WSAL_VAL > 0) | (p.SEMP_VAL > 0) | (p.FRSE_VAL > 0)).to_numpy())):
        own[name] = WEEKLY[y] * weeks * use
        total = pd.Series(own[name]).groupby(unit).sum().reindex(u.index).to_numpy()
        print(f"  {name}: {(np.abs(total - wk) <= 1).mean():.5f}, misses {(np.abs(total - wk) > 1).sum()}, too high {(total > wk + 1).sum()}, too low {(total < wk - 1).sum()}")

    # Ways to pick the two people.
    head = np.zeros(len(p), bool)
    first, spouse, partner = picks["head"]
    head[first.dropna().astype(int)] = True
    second = np.where(np.isnan(spouse), partner, spouse)
    has = ~np.isnan(second)
    inside = has.copy()
    inside[has] = unit[second[has].astype(int)] == u.index.to_numpy()[has]
    pair = head.copy()
    pair[second[inside].astype(int)] = True
    # As the model picks them: the household's reference person, the other head or spouse of that person's tax unit, or the
    # household head's unmarried partner; every tax head or spouse when the unit doesn't hold the reference person.
    ref = p.hh_ref.to_numpy()
    filer = (p.DEP_STAT == 0).to_numpy()
    tax = p.TAX_ID.to_numpy()
    same_return = np.isin(tax, tax[ref]) & filer & ~ref
    has_ref = np.isin(unit, unit[ref])
    has_spouse = np.isin(unit, unit[same_return])
    partner_flag = p.PERRP.isin([43, 44, 46, 47]).to_numpy()
    model = np.where(has_ref, ref | same_return | (~has_spouse & partner_flag), filer)

    table, kept = [], {}
    for who, member in (("SPM_HEAD and spouse or partner", pair), ("as the model picks them", model)):
        counts = pd.Series(member).groupby(unit).sum().reindex(u.index).to_numpy()
        print(f"\n{who}: units by number of people picked {pd.Series(counts).value_counts().sort_index().to_dict()}")
        low = lowest(p, u, member, paid)
        total = pd.Series(np.where(member, paid, 0)).groupby(unit).sum().reindex(u.index).to_numpy()
        top = pd.Series(np.where(member, paid, 0)).groupby(unit).max().reindex(u.index).to_numpy()
        less = np.where(counts > 1, total - top, total)  # the model's way with three or more people
        for label in ("weeks, positive pay", "any weeks"):
            # The lowest of each person's pay less own expense, or the lower earner's pay less that person's own expense.
            net = lowest(p, u, member, paid - own[label])
            order = p.assign(m=member, paid=paid, own=own[label])
            order = order[order.m].sort_values(["paid", "own"], ascending=[True, False]).groupby("SPM_ID").first().reindex(u.index)
            net_of_low = (order.paid - order.own).fillna(0).to_numpy(float)
            for how, value, base in (("lowest net pay", net, low), ("net pay of the lower paid", net_of_low, low), ("lowest net pay, model's sum less top", net, less)):
                for rule, amount in rules(wk, cc, base, value).items():
                    hit = np.abs(amount - cap) <= 1
                    table.append({"people": who, "own expense": label, "how": how, "rule": rule, "of units with an expense": hit[either].mean(),
                                  "with care": hit[care].mean(), "misses": int((~hit).sum())})
                    kept[(who, label, how, rule[0])] = amount
    t = pd.DataFrame(table)
    t = t[(t.rule.str[0] == "e") | ((t["own expense"] == "weeks, positive pay") & (t.how != "net pay of the lower paid"))]
    print(t.to_string(index=False, float_format=lambda v: f"{v:.5f}"))

    rows1 = first.to_numpy().astype(int)
    one = paid[rows1]
    two, own_two = np.zeros(len(u)), np.zeros(len(u))
    mine = own["weeks, positive pay"]
    own_one = mine[rows1]
    two[inside], own_two[inside] = paid[second[inside].astype(int)], mine[second[inside].astype(int)]
    low = np.where(inside, np.minimum(one, two), one)
    own_low = np.where(inside & (two < one), own_two, own_one)
    married = inside & ~np.isnan(spouse)
    partners = inside & ~married
    lone = ~inside
    both, oneonly, none = (one > 0) & (two > 0), (one > 0) != (two > 0), (one <= 0) & (two <= 0)
    binds = care & (low - own_low < cc)
    groups = {
        "Married, one earner": married & oneonly,
        "  with child care": married & oneonly & care,
        "Married, two earners": married & both,
        "  with child care, lower pay below own work expense": married & both & care & (low < own_low),
        "  with child care, cap binds above that": married & both & binds & (low >= own_low),
        "Married, no earner": married & none,
        "Partners, one earner": partners & oneonly,
        "  with child care ": partners & oneonly & care,
        "Partners, two earners": partners & both,
        "  with child care, cap binds": partners & both & binds,
        "Partners, no earner": partners & none,
        "Single reference person, paid": lone & (one > 0),
        "  with child care, cap binds ": lone & (one > 0) & binds,
        "Single reference person, no pay": lone & (one <= 0),
        "  with child care  ": lone & (one <= 0) & care,
        "Reference person or spouse with a loss": (pay[rows1] < 0) | (inside & (np.where(inside, pay[np.where(inside, second, 0).astype(int)], 0) < 0)),
        "Every unit with child care": care,
        "Every unit with either expense": either,
    }
    names = {"a": "a today", "b": "b", "d": "c/d", "e": "e own"}
    rows = []
    for name, mask in groups.items():
        use = mask & either
        row = {"group": name, "units": int(use.sum())}
        for letter, title in names.items():
            for who, short in (("SPM_HEAD and spouse or partner", ""), ("as the model picks them", " (model)")):
                if short and letter not in "ae":
                    continue
                amount = kept[(who, "weeks, positive pay", "lowest net pay" if letter == "e" or not short else "lowest net pay, model's sum less top", letter)]
                row[title + short] = int((np.abs(amount - cap) <= 1)[use].sum())
        rows.append(row)
    print(f"\n20{y} ASEC (income year 20{y - 1}): units with work or child care expenses, and how many each rule matches within $1")
    print(pd.DataFrame(rows).to_string(index=False))

    people = p.assign(own=np.round(mine)).set_index("SPM_ID")
    for who, short in (("SPM_HEAD and spouse or partner", "best"), ("as the model picks them", "model")):
        amount = kept[(who, "weeks, positive pay", "lowest net pay", "e")]
        miss = np.abs(amount - cap) > 1
        show = u.assign(rule=amount)[miss]
        print(f"\nMisses of rule e, {who}: {int(miss.sum())}. Up to ten, with each unit's people:")
        for i in show.sample(min(10, len(show)), random_state=1).index:
            s = show.loc[i]
            print(f"\nunit {i}: work {s.wk:.0f}, care {s.cc:.0f}, Census {s.cap:.0f}, rule {s['rule']:.0f}")
            print(people.loc[[i], ["A_LINENO", "A_AGE", "PERRP", "SPM_HEAD", "A_SPOUSE", "PECOHAB", "PEPAR1", "PEPAR2", "WKSWORK", "own", "PEARNVAL", "SEMP_VAL", "TAX_ID", "DEP_STAT"]].to_string(index=False))
    summary[f"20{y}"] = {"units": len(u), "groups": rows, "fits": t.to_dict("records")}


def main():
    summary = {"stamp": {"weekly work expense": WEEKLY, "source": "Census public CPS ASEC person files", "files": [URL.format(y=y) for y in YEARS]}}
    for y in YEARS:
        print("=" * 100)
        study(y, summary)
    (OUT / "match.json").write_text(json.dumps(summary, indent=1, default=str))


main()
