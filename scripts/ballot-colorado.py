"""The 2026 ballot measures and the Montana flat tax, computed again on the state file of 17 October (microcosm#2134). A size, not a correction.

For scratch/tools/trial.py; its interface is in progress/tools.md. The evidence behind every figure is in out/spec-ballot-montana.md, and
the job US + core should run is in out/github-job.md. The state file is about 10 GB, so this runs on a GitHub runner, not on this machine.
    trial.py plan    specs/ballot-montana.py                                            look at it without the model
    trial.py extract specs/ballot-montana.py OUT.json --case co_amendment87_2027 --file F.h5     count the state's records, no model
    trial.py run     specs/ballot-montana.py OUT.json --case co_amendment87_2027 --file F.h5     both arms

Every figure is one state's income tax after a change of law minus the same tax before it, added up with the file's weights. Plus means the
state collects more, as both dashboards write it.
ca_prop3_2031         California Proposition 3. Current law: the rates above 9.3% end after 2030. After: they stay
co_amendment87_2027   Colorado Amendment 87. Before: 4.4% flat. After: six rates from 3.7% to 8.4%
wa_i645_2028, _2029   Washington I-645. Current law: 9.9% on income above $1m from 2028. After: no such tax
mt_flat_tax_2028, _2029   Montana, the governor's proposal: top rate 5.4% to 5.0% (4.7% from 2029), state EITC 20% to 30% of the federal credit.
                      rate_only and credit_only run each half on its own
A case ending in _net also works out household net income, so it can count households the way the dashboards did. It needs more memory and must
stay at one block. The ballot code worked out net income first, because the order changed the answer then (policyengine-us#9740, fixed 20 November).

Which model. The published figures used policyengine-us 2.72.4 (ballot) and 2.153.8 (Montana). The same module runs on both and on 2.230.2.
Differences on 2.230.2:
- Colorado's voters passed Amendment 87, so 2.230.2 has the six rates as current law from 2027 and no longer has the switch the dashboard used
  (gov.contrib.states.co.progressive_income_tax.in_effect). Here "flat_rate" sets all six rates to 4.4% and "graduated" is the measure.
  The withheld tax that feeds the federal deduction followed the flat rate in both of the dashboard's runs; 2.230.2 moves it too. "graduated"
  puts the flat one back, to copy the dashboard. "current_law" is 2.230.2 as it is, and its figure ends in _withholding_moves.
- California, Washington and Montana take the same parameters as the originals. Other rules in all four states changed since, so the stored arm
  on 2.230.2 won't equal the published figure. Check the stored arm against it on the original version.
Both originals set the missing parent ids to 0, because the model refuses missing values. _fill does the same, in every law.

Without trial.py: measures(build, name), where build(reform=None) returns a policyengine_us Microsimulation on that state's households with
dataset_end_year set to the case's year and the parent ids filled in. It returns {figure: number}, without the figures about withdrawals.
"""
import gc

import numpy as np

GROUP, FILE = "ballot-montana", "766b7c7"
COLUMN, TOP, SMALL = "taxable_sep_distributions", 1_000_000, 1.0  # a change of $1 or less doesn't count, as in both dashboards
AFTER = "2100-12-31"

CA_SWITCH = {"gov.contrib.states.ca.prop3.in_effect": {f"2031-01-01.{AFTER}": True}}
WA_REPEAL = {"gov.states.wa.tax.income.millionaires_tax.in_effect": {f"2028-01-01.{AFTER}": False}}
CO_SWITCH = "gov.contrib.states.co.progressive_income_tax.in_effect"  # 2.72.4 only
CO_FLAT = {f"gov.states.co.tax.income.graduated_rate[{i}].rate": {f"2027-01-01.{AFTER}": 0.044} for i in range(6)}
MT_RATE = {f"gov.states.mt.tax.income.main.{s}[1].rate": {"2028-01-01.2028-12-31": 0.05, f"2029-01-01.{AFTER}": 0.047}
           for s in ("single", "joint", "head_of_household", "separate", "surviving_spouse")}
MT_CREDIT = {"gov.states.mt.tax.income.credits.eitc.match": {f"2028-01-01.{AFTER}": 0.3}}


# ---------------------------------------------------------------- the laws

def _co_has_switch():
    """True on versions from before the vote, where the measure is a switch and current law is flat."""
    from policyengine_us.system import system
    try: system.parameters.get_child(CO_SWITCH); return True
    except Exception: return False


def co_flat_rate(year):
    if _co_has_switch(): return None  # flat is current law there
    from policyengine_core.reforms import Reform
    return Reform.from_dict(CO_FLAT, country_id="us")


def co_graduated(year):
    from policyengine_core.reforms import Reform
    if _co_has_switch(): return Reform.from_dict({CO_SWITCH: {f"2027-01-01.{AFTER}": True}}, country_id="us")
    from policyengine_us.model_api import USD, YEAR, Person, StateCode, Variable, max_

    class co_withheld_income_tax(Variable):  # the formula 2.230.2 has for the years before 2027, which is 2.72.4's for every year
        value_type = float
        entity = Person
        label = "Colorado withheld income tax"
        defined_for = StateCode.CO
        unit = USD
        definition_period = YEAR

        def formula(person, period, parameters):
            agi = person("adjusted_gross_income_person", period)
            standard_deduction = parameters(period).gov.irs.deductions.standard.amount["SINGLE"]
            return parameters(period).gov.states.co.tax.income.rate * max_(agi - standard_deduction, 0)

    class graduated_with_flat_withholding(Reform):
        def apply(self): self.replace_variable(co_withheld_income_tax)

    return graduated_with_flat_withholding


CO_CREDIT = {"gov.states.co.tax.income.credits.family_affordability.amount": {"2027-01-01.2027-12-31": 3_273}}


def co_with_credit(law):
    """The same law with the family affordability credit paid in 2027 at $3,273, the amount 2.72.4 had. Later versions set it to zero from 2026."""
    def make(year):
        from policyengine_core.reforms import Reform
        credit, base = Reform.from_dict(CO_CREDIT, country_id="us"), law(year); assert base is not None, "this version has the credit already"

        class with_credit(Reform):
            def apply(self): base.apply(self); credit.apply(self)

        return with_credit
    return make


def _fill(tables, b):
    """Missing parent ids become 0, "not known", as subset.py and build_dataset.py did. The survey half and its copies have none."""
    for c in ("parent_1_id", "parent_2_id"):
        if c in tables["person"]: tables["person"][c] = tables["person"][c].fillna(0).astype("int64")


# ---------------------------------------------------------------- what is counted

def _measure(tax, net):
    def measure(sim, law, b):
        first = {"net": b.array(sim, "household_net_income")} if net == "first" else {}
        t, w = b.array(sim, tax), b.weight(sim, "tax_unit")
        h, hw = b.array(sim, tax, "household"), b.weight(sim, "household")
        last = {"net": b.array(sim, "household_net_income")} if net == "last" else {}
        b.keep(tax=t, w=w, home_tax=h, hw=hw, agi=b.array(sim, "adjusted_gross_income"), **first, **last)
        return {"state_tax": float((t * w).sum()), "state_tax_by_household": float((h * hw).sum())}
    return measure


def _touched(b, n):
    """Tax units and households where somebody holds a withdrawal on a copied record: the only ones this trial changes."""
    if b.tables is None: return None, None
    p, u, h = b.tables["person"], b.tables["tax_unit"], b.tables["household"]; assert len(u) == n, "the model has other tax units than the file"
    held = p[(p.person_support_clone_index.to_numpy(int) > 0) & (p[COLUMN].to_numpy(float) > 0)]
    return u.tax_unit_id.isin(held.person_tax_unit_id).to_numpy(), h.household_id.isin(held.person_household_id).to_numpy()


def _compare(pairs):
    """pairs: {ending: (law before, law after)}. The first is the figure; the others give only the change in state tax."""
    def compare(b):
        out = {}
        for i, (end, (before, after)) in enumerate(pairs.items()):
            x, y = b.kept[before], b.kept[after]; d, w = y["tax"] - x["tax"], x["w"]; out["change" + end] = float((d * w).sum())
            if i: continue
            home, hw = y["home_tax"] - x["home_tax"], x["hw"]; more, less, top = d > SMALL, d < -SMALL, x["agi"] >= TOP; moved = np.abs(home) > SMALL
            out |= {"change_by_household": float((home * hw).sum()), "before": float((x["tax"] * w).sum()), "top_change": float((d * w)[top].sum()),
                    "top_units": float(w[top].sum()), "top_units|records": int(top.sum()), "more": float(w[more].sum()), "more|records": int(more.sum()),
                    "less": float(w[less].sum()), "less|records": int(less.sum()), "homes": len(hw), "homes_w": float(hw.sum()), "homes_w2": float((hw ** 2).sum()),
                    "moved": int(moved.sum()), "moved_w": float(hw[moved].sum()), "moved_w2": float((hw[moved] ** 2).sum())}
            units, homes = _touched(b, len(d))
            if units is not None:
                out |= {"touched_change": float((d * w)[units].sum()), "touched_before": float((x["tax"] * w)[units].sum()), "touched_units|records": int(units.sum()),
                        "touched_moved|records": int((units & (more | less)).sum()), "touched_top|records": int((units & top).sum()), "others_change": float((d * w)[~units].sum())}
            if "net" in x:
                g = y["net"] - x["net"]; on = np.abs(g) > SMALL
                out |= {"net_change": float((g * hw).sum()), "gain_any": float(hw[g > 0].sum()), "gain_any|records": int((g > 0).sum()), "gain": float(hw[g > SMALL].sum()), "lose": float(hw[g < -SMALL].sum()),
                        "net_moved": int(on.sum()), "net_moved_w": float(hw[on].sum()), "net_moved_w2": float((hw[on] ** 2).sum())}
        return out
    return compare


def _figures(pairs):
    def figures(t):
        c = t["compare"]; kish = lambda w, w2: c[w] ** 2 / c[w2] if c.get(w2) else None
        f = {"state_revenue_change": c["change"], "state_income_tax_before": c["before"], "tax_units_paying_more": c["more"], "tax_units_paying_less": c["less"],
             "share_of_change_from_agi_1m_plus": c["top_change"] / c["change"] if c["change"] else None, "sample_households": c["homes"], "weighted_households": c["homes_w"],
             "effective_households": kish("homes_w", "homes_w2"), "sample_households_whose_state_tax_moves": c["moved"], "effective_households_whose_state_tax_moves": kish("moved_w", "moved_w2")}
        f |= {"state_revenue_change" + end: c["change" + end] for end in list(pairs)[1:]}
        if "touched_change" in c: f |= {"change_from_units_with_a_copied_withdrawal": c["touched_change"], "change_from_everybody_else": c["others_change"], "records_units_with_a_copied_withdrawal": c["touched_units|records"],
                                        "records_of_those_whose_tax_moves": c["touched_moved|records"], "records_of_those_with_agi_1m_plus_before": c["touched_top|records"]}
        if "net_change" in c: f |= {"net_income_change": c["net_change"], "households_gaining_anything": c["gain_any"], "households_gaining_over_1": c["gain"], "households_losing_over_1": c["lose"],
                                    "sample_households_affected": c["net_moved"], "effective_households_affected": kish("net_moved_w", "net_moved_w2")}
        return f
    return figures


# ---------------------------------------------------------------- the published figures

BALLOT = ("PolicyEngine/ballot-measures-2026 at 45ed620, frontend/public/data/metrics.csv and manifest.json; policyengine-us 2.72.4", "2026-10-30")
MONTANA = ("PolicyEngine/montana-flat-tax-dashboard at f5989d9, frontend/public/data/metrics.csv; policyengine-us 2.153.8", "2026-11-25")


def _published(where, **values): return {k: dict(value=v, source=where[0], date=where[1]) for k, v in values.items()}


def _ballot(change, before, more, less, top, homes, weighted, net, affected):
    return _published(BALLOT, state_revenue_change=change, state_income_tax_before=before, tax_units_paying_more=more, tax_units_paying_less=less, share_of_change_from_agi_1m_plus=top,
                      sample_households=homes, weighted_households=weighted, net_income_change=net, sample_households_affected=affected)


def _montana(change, rate, credit, before, weighted, anything, gain, lose):
    return _published(MONTANA, state_revenue_change=change, state_revenue_change_rate_only=rate, state_revenue_change_credit_only=credit, state_income_tax_before=before, sample_households=6039,
                      weighted_households=weighted, households_gaining_anything=anything, households_gaining_over_1=gain, households_losing_over_1=lose)


# ---------------------------------------------------------------- the cases

def _cases():
    law = lambda reform=None: dict(reform=reform, data=_fill); now = {"current_law": law()}; plain = {"": ("current_law", "measure")}
    co = {"current_law": law(), "flat_rate": law(co_flat_rate), "graduated": law(co_graduated)}; mt = now | {"measure": law(MT_RATE | MT_CREDIT)}
    # name, FIPS, year, tax, blocks, laws, pairs, when the original worked out net income, published
    todo = [("ca_prop3_2031", 6, 2031, "ca_income_tax", 4, now | {"measure": law(CA_SWITCH)}, plain, "first",
             _ballot(10136524359.129168, 157783196911.448, 553036.97, 0.0, 0.968058, 162907, 14388709.160, -10136520033.0, 6461)),
            ("co_amendment87_2027", 8, 2027, "co_income_tax", 1, co, {"": ("flat_rate", "graduated"), "_withholding_moves": ("flat_rate", "current_law")}, "first",
             _ballot(1425814436.891333, 11899755526.456, 84199.53, 2378068.40, 1.255591, 30033, 2208623.331, -1425815463.0, 22037)),
            ("wa_i645_2028", 53, 2028, "wa_income_tax", 1, now | {"measure": law(WA_REPEAL)}, plain, "first",
             _ballot(-3660291878.250116, 4220628936.153, 0.0, 59591.78, 0.998803, 37934, 2881717.007, 3660293204.0, 447)),
            ("wa_i645_2029", 53, 2029, "wa_income_tax", 1, now | {"measure": law(WA_REPEAL)}, plain, "first",
             _ballot(-3946572690.419114, 4467049307.341, 0.0, 61454.24, 0.998662, 37934, 2892857.177, 3946574379.0, 495))]
    credit = {"current_law": law(), "flat_rate": law(co_flat_rate), "graduated": law(co_graduated), "flat_rate_credit": law(co_with_credit(co_flat_rate)), "graduated_credit": law(co_with_credit(co_graduated))}
    todo.append(("co_amendment87_2027_credit", 8, 2027, "co_income_tax", 1, credit, {"": ("flat_rate_credit", "graduated_credit"), "_credit_off": ("flat_rate", "graduated"),
                 "_credit_back_flat": ("flat_rate", "flat_rate_credit")}, "first", next(x[-1] for x in todo if x[0] == "co_amendment87_2027")))
    half = {"rate_only": law(MT_RATE), "credit_only": law(MT_CREDIT)}; halves = plain | {"_rate_only": ("current_law", "rate_only"), "_credit_only": ("current_law", "credit_only")}
    todo += [("mt_flat_tax_2028", 30, 2028, "mt_income_tax", 1, mt | half, halves, "last",
              _montana(-82308966.32470937, -65998120.76, -16310845.56, 2339293292.128, 425965.66, 169171.48, 168090.59, 2649.76)),
             ("mt_flat_tax_2029", 30, 2029, "mt_income_tax", 1, mt | half, halves, "last",
              _montana(-138853047.41938138, -122573856.08, -16279191.34, 2466154486.316, 427612.31, 171528.92, 171373.63, 2670.68))]
    out = []
    for name, state, year, tax, blocks, laws, pairs, net, published in todo:
        for end, when, n in (("", None, blocks), ("_net", net, 1)):
            out.append(dict(name=name + end, state=state, year=year, blocks=n, laws=laws, measure=_measure(tax, when), compare=_compare(pairs), figures=_figures(pairs), published=published))
    return out


CASES = _cases()


# ---------------------------------------------------------------- without trial.py

class _Plain:
    """The few parts of trial.py's block object that _measure and _compare use."""
    tables = None

    def __init__(self, year): self.year, self.law, self.kept = year, None, {}

    def array(self, sim, name, to=None): return np.asarray(sim.calculate(name, self.year, **({"map_to": to} if to else {}))).astype(float)

    def weight(self, sim, entity): return self.array(sim, f"{entity}_weight")

    def keep(self, **arrays): self.kept.setdefault(self.law, {}).update(arrays)


def measures(build, name):
    """One case's figures from build(reform=None), one simulation at a time."""
    case = next(c for c in CASES if c["name"] == name); b, t = _Plain(case["year"]), {}
    for law, parts in case["laws"].items():
        reform = parts["reform"]
        if callable(reform): reform = reform(case["year"])
        elif reform is not None:
            from policyengine_core.reforms import Reform
            reform = Reform.from_dict(reform, country_id="us")
        b.law = law; sim = build() if reform is None else build(reform=reform); t[law] = case["measure"](sim, law, b); del sim; gc.collect()
    t["compare"] = case["compare"](b); return case["figures"](t)
