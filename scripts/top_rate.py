"""Why does a 39.6% top rate raise more on one data file than on another?

    python -B top_rate.py unit BUILD.h5 YEAR OUT.pkl [reform]     one row per tax return, kept on this machine (needs policyengine-us)
    python -B top_rate.py report NAME=OUT.pkl [NAME=OUT.pkl ...]  totals only; each file after the first is compared with the first
    python -B top_rate.py --selftest

The reform raises the 37% rate to 39.6%, thresholds unchanged, no behavior change. What it raises from a filer is 2.6% of the income taxed
at 37%: taxable income less the gains and dividends taxed at their own rates, above the top threshold (less the same for income excluded
as earned abroad). The alternative minimum tax takes a little back, so the reform run can come out slightly lower.
Dependents' own returns aren't in these tables. Sources are filers' own (head and spouse), before losses and adjustments are limited.
The builds are public files of synthetic and survey-based records. No row or id is printed; the largest record's amount and weight are.
"""
import sys
import numpy as np, pandas as pd

SOURCES = """employment_income self_employment_income sstb_self_employment_income partnership_s_corp_income partnership_income s_corp_income passive_partnership_s_corp_income
taxable_interest_income non_qualified_dividend_income qualified_dividend_income long_term_capital_gains short_term_capital_gains long_term_capital_gains_on_collectibles non_sch_d_capital_gains
taxable_pension_income taxable_ira_distributions taxable_401k_distributions taxable_403b_distributions taxable_sep_distributions keogh_distributions
rental_income estate_income farm_income farm_operations_income farm_rent_income alimony_income miscellaneous_income salt_refund_income taxable_unemployment_compensation""".split()
UNIT = """adjusted_gross_income taxable_income taxable_income_plus_section_911_exclusion capital_gains_excluded_from_taxable_income foreign_earned_income_exclusion
taxable_income_deductions qualified_business_income_deduction itemized_taxable_income_deductions tax_unit_taxable_social_security loss_ald above_the_line_deductions
alternative_minimum_tax regular_tax_before_credits income_tax""".split()
BANDS = [-np.inf, 5e5, 1e6, 2e6, 5e6, 1e7, 5e7, np.inf]
NAMES = ["under 0.5m", "0.5-1m", "1-2m", "2-5m", "5-10m", "10-50m", "50m+"]


def unit(path, year, out, reform):
    from importlib.metadata import version
    from policyengine_us import Microsimulation
    def sim(**kw):
        try: return Microsimulation(dataset=path, dataset_end_year=year, **kw)
        except TypeError: return Microsimulation(dataset=path, **kw)
    s = sim(); known = s.tax_benefit_system.variables; v = lambda n, **k: np.asarray(s.calculate(n, year, **k).values)
    t = pd.DataFrame({"tax_unit_id": v("tax_unit_id"), "w": v("tax_unit_weight").astype(float), "status": v("filing_status").astype(str)})
    for n in UNIT:
        if n in known: t[n] = v(n, map_to="tax_unit").astype(float)
    b = s.tax_benefit_system.parameters(f"{year}-01-01").gov.irs.income.bracket; print("rates", b.rates["6"], b.rates["7"])
    top = {k: float(b.thresholds["6"][k]) for k in t.status.unique()}; print("income above these is taxed at the top rate:", top); t["line"] = t.status.map(top)
    ti = t["taxable_income_plus_section_911_exclusion"] if "taxable_income_plus_section_911_exclusion" in t else t.taxable_income
    t["ordinary"] = np.maximum(0, ti - t.capital_gains_excluded_from_taxable_income); away = np.maximum(0, t.foreign_earned_income_exclusion) if "foreign_earned_income_exclusion" in t else 0
    t["above"] = np.maximum(0, np.maximum(0, t.ordinary - t.line) - np.maximum(0, away - t.line))
    own = ~v("is_tax_unit_dependent").astype(bool); pu = v("person_tax_unit_id"); pos = pd.Series(np.arange(len(t)), index=t.tax_unit_id).reindex(pu).to_numpy()
    for n in SOURCES:
        if n in known and known[n].entity.key == "person": t[n] = np.bincount(pos, v(n).astype(float) * own, len(t))
    with pd.HDFStore(path, "r") as h:  # the survey person behind each head, and which copy, to follow a return from one build to the next
        n = h.get_storer("person").nrows; p = pd.concat([h.select("person", columns=["person_id", "person_source_id", "person_support_clone_index"], start=a, stop=a + 100_000) for a in range(0, n, 100_000)])
    assert np.array_equal(p.person_id.to_numpy(), v("person_id")), "the model's rows are in another order"
    head = v("is_tax_unit_head").astype(bool); q = pd.DataFrame({"u": pos[head], "src": p.person_source_id.astype(str).to_numpy()[head], "copy": p.person_support_clone_index.to_numpy(int)[head]}).drop_duplicates("u").set_index("u")
    t["src"], t["copy"] = q.src.reindex(range(len(t))).fillna("none").to_numpy(), q["copy"].reindex(range(len(t))).fillna(-1).to_numpy(int)
    t.attrs = dict(model=version("policyengine-us"), year=year, path=path.split("/")[-2])
    if reform:
        from policyengine_core.reforms import Reform
        r = sim(reform=Reform.from_dict({"gov.irs.income.bracket.rates.7": {f"{year}-01-01.{year}-12-31": 0.396}}, country_id="us")); out_b = {}
        for n in ("income_tax", "dependent_income_tax", "household_tax", "household_benefits", "household_net_income", "state_income_tax"):
            if n in known: out_b[n] = round(float((r.calculate(n, year).sum() - s.calculate(n, year).sum()) / 1e9), 3)
        print("reform less current law, $bn:", out_b); t.attrs["reform"] = out_b
    pd.to_pickle(t, out); print(t.attrs, "returns", len(t))


def bn(x): return float(np.sum(x)) / 1e9


def table(rows, index): print(pd.DataFrame(rows, index=index).round(3).to_string())


def one(name, t):
    c = t.above * t.w / 1e9; on = t.above > 0; tot = c.sum(); s = np.sort(c.to_numpy())[::-1]; big = c.to_numpy().argmax()
    print(f"\n==== {name}: {t.attrs}")
    print(f"income taxed at the top rate {tot:.1f}bn; 2.6% of it {0.026 * tot:.2f}bn; returns {t.w[on].sum() / 1e3:,.0f} thousand from {int(on.sum()):,} records; median weight of those {t.w[on].median():,.1f}, largest {t.w[on].max():,.0f}")
    print("share held by the largest 1, 5, 10, 25, 100, 500 records:", [round(float(s[:k].sum() / tot), 4) for k in (1, 5, 10, 25, 100, 500)], "| records' effective number", round(float(tot ** 2 / (c ** 2).sum()), 1))
    print(f"largest record: {c.iloc[big]:.2f}bn, amount above the line {t.above.iloc[big]:,.0f}, weight {t.w.iloc[big]:,.0f}, copy {t['copy'].iloc[big]}")
    print("survey records", round(c[t["copy"] == 0].sum(), 1), "copies", round(c[t["copy"] > 0].sum(), 1), "no source", round(c[t["copy"] < 0].sum(), 1))
    band = pd.cut(t.adjusted_gross_income, BANDS, labels=NAMES); g = lambda x: (x * t.w).groupby(band, observed=False).sum()
    table({"returns_k": g(pd.Series(1.0, t.index)) / 1e3, "agi_b": g(t.adjusted_gross_income) / 1e9, "ordinary_b": g(t.ordinary) / 1e9, "taxed_at_top_b": g(t.above) / 1e9, "records": pd.Series(1, t.index).groupby(band, observed=False).sum()}, NAMES)


def mix(t):
    on = t.above > 0; cols = [c for c in [*SOURCES, *UNIT, "ordinary", "above"] if c in t]
    return pd.Series({c: bn((t[c] * t.w)[on]) for c in cols}), pd.Series({c: bn(t[c] * t.w) for c in cols})


def follow(a, b):
    """Split the change into returns in both builds (weights, then amounts) and returns in only one."""
    k = ["src", "copy"]; ok = lambda t: t[(t["copy"] >= 0) & ~t.duplicated(k, keep=False)][[*k, "w", "above", "adjusted_gross_income"]]
    x, y = ok(a), ok(b); m = x.merge(y, on=k, how="outer", suffixes=("_a", "_b"), indicator=True); both = m[m._merge == "both"]; f = lambda t: bn(t.above * t.w)
    print(f"returns that can be followed: {len(both):,} of {len(a):,} and {len(b):,}; they hold {bn(both.above_a * both.w_a):.1f} of {f(a):.1f}, and {bn(both.above_b * both.w_b):.1f} of {f(b):.1f}")
    print(f"  same amounts, new weights {bn((both.w_b - both.w_a) * both.above_a):+.1f}; new amounts at the new weights {bn((both.above_b - both.above_a) * both.w_b):+.1f}")
    print(f"  the other way round: new amounts at old weights {bn((both.above_b - both.above_a) * both.w_a):+.1f}; new weights at the new amounts {bn((both.w_b - both.w_a) * both.above_b):+.1f}")
    print(f"  returns in only the first, or not followable {bn(both.above_a * both.w_a) - f(a):+.1f}; only the second {f(b) - bn(both.above_b * both.w_b):+.1f}")


def report(named):
    first = None
    for name, t in named:
        one(name, t); top, everyone = mix(t)
        if first is None: first = (name, t, top, everyone); table({name + "_top": top, name + "_all": everyone}, top.index); continue
        i = first[2].index.union(top.index, sort=False); table({first[0] + "_top": first[2].reindex(i), name + "_top": top.reindex(i), "change_top": top.reindex(i) - first[2].reindex(i), first[0] + "_all": first[3].reindex(i), name + "_all": everyone.reindex(i), "change_all": everyone.reindex(i) - first[3].reindex(i)}, i)
        print(f"\n{first[0]} to {name}"); follow(first[1], t)


def selftest():
    a = pd.DataFrame(dict(w=[2.0, 1.0, 5.0], above=[1e9, 0, 2e9], ordinary=[1.5e9, 1e5, 3e9], adjusted_gross_income=[2e9, 1e5, 3e9], src=["a", "b", "c"], copy=[0, 1, 1])); b = a.copy(); b["w"] = [3.0, 1.0, 5.0]; b["above"] = [2e9, 0, 2e9]; b.loc[2, "src"] = "d"
    report([("x", a), ("y", b)]); f = lambda t: bn(t.above * t.w); assert f(a) == 12 and f(b) == 16; print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1] == "--selftest": selftest()
    elif sys.argv[1] == "unit": unit(sys.argv[2], int(sys.argv[3]), sys.argv[4], "reform" in sys.argv[5:])
    else: report([(k, pd.read_pickle(v)) for k, v in (x.split("=", 1) for x in sys.argv[2:])])
