"""How much income do dependents hold on the Census records of a US local-area file, and which amounts repeat? Totals only.

    python census_dependents.py FILE.h5 OUTDIR [--answer-growth 1.0] [--no-repeats]
    python census_dependents.py --selftest

Needs h5py, numpy and pandas. Reads both pandas layouts (table and fixed) by row slices, and keeps under 1 GB: non-zero
amounts go to temporary files in OUTDIR. Writes, in the file's own weights and dollars:
  dependents.csv  by column and group (Census dependents under 15, dependents 15 and over, filers): people, dollars held,
                  and dollars above the person's own Census answer. Losses are counted apart.
  repeats.csv     for every person income column, the ten commonest non-zero amounts: records, weighted dollars, and the
                  largest state's share of them.
How "above the answer" is counted. The Census asks people 15 and over about interest, dividends and rent together, about
retirement income, and about Social Security. A person's gains in such a group are above the answer by group total less
answer, spread over the group's columns in proportion. Columns the Census doesn't ask about count in full, and so does
everything under 15. "Other income" (child support, unemployment, veterans, workers' compensation, alimony) is asked, but
the file doesn't keep that answer, so those columns show no figure at 15 and over. Answers are in 2024 dollars: for a file
aged to another year give --answer-growth, or the comparison is off by the growth.
With --no-repeats the second table is neither written nor printed: use it wherever the log or the output is public.
"""
import io, json, os, pickle, re, shutil, sys, tempfile
import h5py, numpy as np, pandas as pd

STEP = 10_000
CENSUS = "acs_2024_1yr"
NATIVE = ["employment_income_before_lsr", "self_employment_income_before_lsr", "sstb_self_employment_income_before_lsr"]
ASKED = {
    "acs_interest_dividend_rental_income": ["taxable_interest_income", "tax_exempt_interest_income", "qualified_dividend_income", "non_qualified_dividend_income", "rental_income", "farm_rent_income", "estate_income"],
    "acs_retirement_income": ["taxable_private_pension_income", "tax_exempt_private_pension_income", "taxable_public_pension_income", "tax_exempt_public_pension_income", "taxable_ira_distributions", "tax_exempt_ira_distributions",
                              "taxable_401k_distributions", "tax_exempt_401k_distributions", "taxable_403b_distributions", "tax_exempt_403b_distributions", "taxable_sep_distributions", "tax_exempt_sep_distributions", "keogh_distributions", "disability_benefits"],
    "acs_social_security_income": ["social_security_retirement", "social_security_disability", "social_security_dependents", "social_security_survivors"]}
UNKEPT = ["alimony_income", "child_support_received", "unemployment_compensation", "veterans_benefits", "workers_compensation"]
OTHER = ["short_term_capital_gains", "long_term_capital_gains_before_response", "long_term_capital_gains_on_collectibles", "non_sch_d_capital_gains", "salt_refund_income", "farm_income", "farm_operations_income", "miscellaneous_income",
         "partnership_income", "s_corp_income"]
PART = ["passive_partnership_s_corp_income", "partnership_self_employment_net_earnings"]  # already inside partnership and S corporation income: never add them
KNOWN = NATIVE + [c for v in ASKED.values() for c in v] + UNKEPT + OTHER + PART
# Any other person column that reads like an income is listed in repeats.csv too.
LIKE = re.compile(r"(_income|_income_before_lsr|_distributions|_benefits|_compensation|_gains|_received|_earnings)$")
GROUPS = ["dependents under 15", "dependents 15 and over", "filers"]


class Plain(pickle.Unpickler):
    """Unpickles pandas' stored strings and refuses anything else a pickle could run."""
    def find_class(self, module, name):
        if module.split(".")[0] == "numpy" and name in ("_reconstruct", "ndarray", "dtype", "_frombuffer") or (module, name) == ("_codecs", "encode"): return super().find_class(module, name)
        raise pickle.UnpicklingError(f"refused {module}.{name}")


def unpickle(raw): return Plain(io.BytesIO(bytes(raw))).load()
def text(v): return v.decode() if isinstance(v, bytes) else str(v)


class Table:
    """One stored table, read by column and row slice."""
    def __init__(self, f, name):
        self.g, self.spot, self.whole = f[name], {}, {}
        if "table" in self.g:
            self.t = self.g["table"]; self.n = self.t.shape[0]
            for c in self.t.dtype.names or ():
                kind = self.t.attrs.get(f"{c}_kind") if c.startswith("values_block_") else None
                if kind is None: self.spot[c] = (c, None)
                else: self.spot.update({text(k): (c, i) for i, k in enumerate(unpickle(kind))})
            return
        self.t = None
        for k in self.g:
            if not k.endswith("_items"): continue
            v = self.g[k]; labels = unpickle(v[0].tobytes()).ravel() if h5py.check_vlen_dtype(v.dtype) is not None else v[()]
            self.spot.update({text(c): (k[:-6] + "_values", i) for i, c in enumerate(labels)})
        self.n = max(self.g[b].shape[0] for b, _ in self.spot.values() if self.g[b].ndim == 2)

    def __contains__(self, c): return c in self.spot

    def strings(self, c):
        """A text column of a fixed table as small codes: it is stored as one pickle, so it is read whole, once."""
        if c not in self.whole:
            b, i = self.spot[c]; o = np.asarray(unpickle(self.g[b][0].tobytes()), object)
            o = o.ravel() if o.size == self.n else o[:, i] if o.shape[0] == self.n else o[i]
            code, names = pd.factorize(o); self.whole[c] = (code.astype(np.int32), np.array([text(x) for x in names] + [""], object))
        return self.whole[c]

    def read(self, want):
        for a in range(0, self.n, STEP):
            z, out, got = min(a + STEP, self.n), {}, {}
            x = self.t.fields(sorted({self.spot[c][0] for c in want}))[a:z] if self.t is not None else None
            for c in want:
                b, i = self.spot[c]
                if x is not None: v = x[b] if i is None else x[b][:, i]; out[c] = np.array([text(k) for k in v], object) if v.dtype.kind in "SO" else v; continue
                if h5py.check_vlen_dtype(self.g[b].dtype) is not None: code, names = self.strings(c); out[c] = names[code[a:z]]; continue
                if b not in got: got[b] = self.g[b][a:z]
                out[c] = got[b][:, i]
            yield a, out


def number(v): return np.asarray(v, np.float64)


def above(x, col, answers, census, old, growth):
    """Dollars of each gain above the person's own answer (rows by columns). NaN where the file doesn't keep the answer."""
    gain = np.clip(x, 0, None); out = np.where(old[:, None], np.nan, gain)
    for c in NATIVE:
        if c in col: out[:, col[c]] = np.where(old, 0.0, gain[:, col[c]])
    for c in OTHER + PART:
        if c in col: out[:, col[c]] = gain[:, col[c]]
    for a, members in ASKED.items():
        j = [col[c] for c in members if c in col]
        if not j or a not in answers: continue
        total = gain[:, j].sum(1); ans = np.clip(np.nan_to_num(answers[a]), 0, None) * growth
        share = np.where(old, np.clip(1 - np.divide(ans, total, out=np.zeros_like(total), where=total > 0), 0, 1), 1.0)
        out[:, j] = gain[:, j] * share[:, None]
    return out


def count(path, outdir, growth=1.0):
    os.makedirs(outdir, exist_ok=True); tmp = tempfile.mkdtemp(dir=outdir)
    try:
        with h5py.File(path, "r") as f:
            H, T = Table(f, "household"), Table(f, "person")
            need = [c for c in ("household_id", "household_weight", "state_fips") if c not in H] + [c for c in ("person_household_id", "tax_unit_role_input", "age") if c not in T]
            if need: raise SystemExit(f"columns missing from this file: {need}")
            mark = [c for c in ("household_spine", "household_support_channel") if c in H]; hid, hw, st, cen = [], [], [], []
            for _, h in H.read(["household_id", "household_weight", "state_fips", *mark]):
                hid.append(h["household_id"].astype(np.int64)); hw.append(number(h["household_weight"])); st.append(number(h["state_fips"]).astype(np.int16)); cen.append(np.any([h[c] == CENSUS for c in mark], 0) if mark else np.zeros(len(hid[-1]), bool))
            hid, hw, st, cen = map(np.concatenate, (hid, hw, st, cen)); o = np.argsort(hid, kind="stable"); hid, hw, st, cen = hid[o], hw[o], st[o], cen[o]
            if not cen.any(): print(f"WARNING: no household is marked {CENSUS}, so dependents.csv is empty of Census records", file=sys.stderr)
            answers = [a for a in ASKED if a in T]; cols = [c for c in KNOWN if c in T]; extra = [c for c in T.spot if c not in KNOWN and LIKE.search(c) and "would_be" not in c]
            col = {c: j for j, c in enumerate(cols)}; files = {c: open(f"{tmp}/{j}", "wb") for j, c in enumerate(cols + extra)}
            weight, state = np.zeros(T.n, np.float32), np.zeros(T.n, np.int16); acc = np.zeros((3, len(cols), 6)); people = np.zeros((3, 2)); blank = {a: 0 for a in answers}; skipped = set()
            for at, p in T.read(list(dict.fromkeys(["person_household_id", "tax_unit_role_input", "age", *answers, *cols, *extra]))):
                key = p["person_household_id"].astype(np.int64); i = np.minimum(np.searchsorted(hid, key), len(hid) - 1)
                if (hid[i] != key).any(): raise SystemExit("a person's household is not in the household table")
                w, z = hw[i], at + len(key); weight[at:z], state[at:z] = w, st[i]; census = cen[i]
                role = pd.Series(p["tax_unit_role_input"]).str.upper().to_numpy(); old = number(p["age"]) >= 15; dep = role == "DEPENDENT"
                if not np.isin(role, ["HEAD", "SPOUSE", "DEPENDENT"]).all(): raise SystemExit(f"unknown tax-unit roles: {sorted(set(role) - {'HEAD', 'SPOUSE', 'DEPENDENT'})}")
                for c in cols + extra:
                    if np.asarray(p[c]).dtype.kind not in "fiub": skipped.add(c); continue
                    v = np.nan_to_num(number(p[c])); k = np.flatnonzero(v); np.rec.fromarrays([(at + k).astype(np.uint32), v[k]], names="row,value").tofile(files[c])
                m = np.flatnonzero(census)
                if not len(m): continue
                x = np.nan_to_num(np.column_stack([number(p[c])[m] for c in cols])); ans = {a: number(p[a])[m] for a in answers}; wm = w[m][:, None]
                for a in answers: blank[a] += int((np.isnan(ans[a]) & old[m]).sum())
                up = above(x, col, ans, census[m], old[m], growth); g = np.where(dep[m], old[m].astype(int), 2)
                for k in range(3):
                    s = g == k; people[k] += [s.sum(), wm[s].sum()]
                    acc[k] += np.column_stack([(x[s] != 0).sum(0), ((x[s] != 0) * wm[s]).sum(0), (np.clip(x[s], 0, None) * wm[s]).sum(0), (np.clip(x[s], None, 0) * wm[s]).sum(0), (up[s] * wm[s]).sum(0) if k < 2 else np.full(len(cols), np.nan), ((np.nan_to_num(up[s]) > 0.5) * wm[s]).sum(0)])
        for v in files.values(): v.close()
        kind = {**{c: "own answer" for c in NATIVE}, **{c: a if a in answers else "asked, answer not in file" for a, v in ASKED.items() for c in v}, **{c: "asked, answer not in file" for c in UNKEPT}, **{c: "not asked" for c in OTHER}, **{c: "part of another column" for c in PART}}
        for a, v in ASKED.items():
            if a not in answers: acc[1][[col[c] for c in v if c in col], 4:] = np.nan
        acc[2, :, 5] = np.nan; acc[1][[col[c] for c in UNKEPT if c in col], 5] = np.nan
        dep_table = pd.DataFrame([dict(column=c, census_question=kind[c], who=GROUPS[k], records=int(acc[k, j, 0]), people_k=acc[k, j, 1] / 1e3, gains_b=acc[k, j, 2] / 1e9, losses_b=acc[k, j, 3] / 1e9, above_answer_b=acc[k, j, 4] / 1e9, people_above_answer_k=acc[k, j, 5] / 1e3) for j, c in enumerate(cols) for k in range(3)])
        rows = []
        for j, c in enumerate(cols + extra):
            r = np.fromfile(f"{tmp}/{j}", dtype=np.dtype([("row", np.uint32), ("value", np.float64)]))
            if not len(r): continue
            v, n = np.unique(r["value"], return_counts=True); top = np.lexsort((np.abs(v), -n))[:10]; total = float((np.abs(r["value"]) * weight[r["row"]]).sum())
            for rank, t in enumerate(top, 1):
                at = r["row"][r["value"] == v[t]]; by = np.bincount(state[at], weight[at].astype(np.float64)); w = by.sum()
                rows.append(dict(column=c, rank=rank, amount=v[t], records=int(n[t]), people_k=w / 1e3, dollars_b=v[t] * w / 1e9, share_of_column=abs(v[t]) * w / total if total else 0.0, largest_state_fips=int(by.argmax()), largest_state_share=by.max() / w if w else 0.0, states=int((by > 0).sum())))
        info = dict(file=os.path.basename(path), bytes=os.path.getsize(path), people=T.n, households=len(hid), census_households=int(cen.sum()), answer_growth=growth, census_people={GROUPS[k]: dict(records=int(people[k, 0]), people_m=people[k, 1] / 1e6) for k in range(3)},
                    answers_blank_at_15_plus=blank, answers_missing=[a for a in ASKED if a not in answers], columns_missing=[c for c in KNOWN if c not in col], not_numbers=sorted(skipped))
        return dep_table, pd.DataFrame(rows), info
    finally: shutil.rmtree(tmp, ignore_errors=True)


def selftest():
    """A made-up file whose answers are worked out by hand."""
    h = np.array([(7, 1e6, 6, CENSUS.encode()), (3, 2e6, 16, CENSUS.encode()), (5, 4e6, 48, b"asec_puf")], [("household_id", "i8"), ("household_weight", "f8"), ("state_fips", "i8"), ("household_spine", "S12")]); nan = np.nan
    person = [("person_household_id", "i8"), ("tax_unit_role_input", "S9"), ("age", "f8"), ("acs_interest_dividend_rental_income", "f8"), ("acs_retirement_income", "f8"), ("taxable_interest_income", "f8"), ("rental_income", "f8"), ("taxable_ira_distributions", "f8"), ("s_corp_income", "f8"), ("alimony_income", "f8")]
    p = np.array([(7, b"HEAD", 40, 100, 0, 300, 0, 0, 5e3, 0), (7, b"DEPENDENT", 16, 100, 0, 300, 100, 50, 0, 0), (3, b"DEPENDENT", 9, nan, nan, 300, 0, 0, -1e3, 20), (3, b"DEPENDENT", 30, 0, 500, 0, -40, 400, 5e3, 20), (5, b"DEPENDENT", 20, nan, nan, 300, 0, 9, 0, 0)], person)
    with tempfile.TemporaryDirectory() as t:
        with h5py.File(f"{t}/x.h5", "w") as f: f["household/table"] = h; f["person/table"] = p
        d, r, i = count(f"{t}/x.h5", t + "/out")
    d = d.set_index(["column", "who"]); r = r.set_index(["column", "amount"]); young, old = GROUPS[:2]; get = lambda c, g, k: d.loc[(c, g), k]
    # 16-year-old, weight 1m: 300 interest and 100 rent against an answer of 100, so 300 of 400 is above it: 225 and 75.
    want = [(get("taxable_interest_income", old, "above_answer_b"), .225), (get("rental_income", old, "above_answer_b"), .075), (get("rental_income", old, "losses_b"), -.08), (get("taxable_ira_distributions", old, "gains_b"), .85), (get("taxable_ira_distributions", old, "above_answer_b"), .05),
            (get("s_corp_income", old, "above_answer_b"), 10), (get("s_corp_income", young, "losses_b"), -2), (get("taxable_interest_income", young, "above_answer_b"), .6), (get("alimony_income", young, "above_answer_b"), .04), (get("taxable_interest_income", old, "records"), 1),
            (r.loc[("taxable_interest_income", 300.0), "records"], 4), (r.loc[("taxable_interest_income", 300.0), "dollars_b"], 300 * 8e6 / 1e9), (r.loc[("taxable_interest_income", 300.0), "largest_state_share"], .5), (r.loc[("s_corp_income", 5e3), "largest_state_fips"], 16)]
    for got, ok in want: assert np.isclose(got, ok), (got, ok)
    assert np.isnan(get("alimony_income", old, "above_answer_b")) and i["census_households"] == 2 and i["answers_missing"] == ["acs_social_security_income"]; print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]: selftest(); sys.exit()
    args = sys.argv[1:]; growth = float(args.pop(args.index("--answer-growth") + 1)) if "--answer-growth" in args else 1.0; args = [a for a in args if a != "--answer-growth"]
    quiet = "--no-repeats" in args; args = [a for a in args if a != "--no-repeats"]
    if len(args) != 2: raise SystemExit(__doc__)
    d, r, info = count(args[0], args[1], growth); d.to_csv(f"{args[1]}/dependents.csv", index=False)
    if not quiet: r.to_csv(f"{args[1]}/repeats.csv", index=False)
    json.dump(info, open(f"{args[1]}/file.json", "w"), indent=1)
    pd.set_option("display.width", 220); pd.set_option("display.max_rows", 1000); pd.set_option("display.max_columns", 30); print(json.dumps(info, indent=1)); s = d[d.who != "filers"]
    print(s[s.census_question != "part of another column"].groupby(["who", "census_question"])[["gains_b", "losses_b", "above_answer_b"]].sum(min_count=1).round(2).to_string()); print(s[s.records > 0].round(3).to_string(index=False))
    if not quiet: print(r.round(4).to_string(index=False))
    try:
        import resource; print("peak memory MB", round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1e6 if sys.platform == "darwin" else 1e3)))
    except ImportError: pass
