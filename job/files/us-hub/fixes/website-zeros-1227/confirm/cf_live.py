"""Check of thirteen reported causes: single homes, entered blank, in the full form that policyengine.org's API sends, and with pieces of it.
Forms: blank = entries only. api = add_yearly_variables of policyengine-api master (every blank plain input gets its default, every other blank
variable gets None, both under the household's year). api3 = api without the three data-year Social Security inputs. cause = blank plus the
named inputs filled. rest = api3 without the named inputs. fix = the API's form with every plain input left out (None for the rest)."""
import copy, json, os, sys, time
import numpy as np
from policyengine_us import CountryTaxBenefitSystem, Simulation
from policyengine_core.enums import Enum, EnumArray

SYSTEM = CountryTaxBenefitSystem()
V = SYSTEM.variables
PLURAL = {e.key: e.plural for e in SYSTEM.entities}
GATE = ["social_security_retirement_data_year", "social_security_retirement_data_year_reported", "social_security_retirement_data_year_age"]


def default(v):  # build_variables in the API's country.py
    if v.value_type is Enum:
        return v.default_value.name
    return v.default_value if isinstance(v.default_value, (int, float, bool)) else None


def api_fill(home, year, leave=(), only=None, plain=True):
    home = copy.deepcopy(home)
    for name, v in V.items():
        if str(v.definition_period) not in ("year", "month", "eternity") or name in leave or (only is not None and name not in only):
            continue
        is_plain = v.is_input_variable()
        if is_plain and not plain:
            continue
        group = home.get(PLURAL[v.entity.key])
        for entity in (group or {}).values():
            if name not in entity:
                entity[name] = {year: default(v) if is_plain else None}
    return json.loads(json.dumps(home))


def one_home(people, year, state, groups=None, home=None, couples=True):
    """A home as the website builds it: one family, tax unit, SPM unit and household, one marital unit for the adults and one for each child."""
    keyed = lambda d: {n: x if isinstance(x, dict) else {year: x} for n, x in d.items()}
    names, groups = list(people), groups or {}
    s = {"people": {p: keyed(d) for p, d in people.items()}}
    for plural, one in (("families", "your family"), ("spm_units", "your household"), ("tax_units", "your tax unit")):
        s[plural] = {one: {"members": names, **keyed(groups.get(plural, {}))}}
    s["households"] = {"your household": {"members": names, "state_name": {year: state}, **keyed(home or {})}}
    if couples:
        adults = [p for p in names if "child" not in p]
        s["marital_units"] = {"your marital unit": {"members": adults}, **{f"{p}'s marital unit": {"members": [p]} for p in names if "child" in p}}
    return s


def show(x):
    x = x.decode_to_str() if isinstance(x, EnumArray) else np.asarray(x)
    return [round(float(i), 2) if x.dtype.kind == "f" else i.item() if hasattr(i, "item") else str(i) for i in x]


ERR = {}
def calc(sim, name, period):
    try:
        got = show(sim.calculate(name, period))
        return got[0] if len(got) == 1 else got
    except Exception as e:
        word = type(e).__name__
        ERR.setdefault(word, str(e).replace("\n", " ")[:420])
        return "FAILS " + word


BASE = ["household_net_income", "household_benefits", "household_tax"]
def answers(situation, see, year):
    try:
        sim = Simulation(situation=situation)
    except Exception as e:
        ERR.setdefault("build " + type(e).__name__, str(e).replace("\n", " ")[:420])
        return "REFUSED " + type(e).__name__
    out = {}
    for name in BASE + see:
        name, _, when = name.partition("@")
        if name in V:
            out[name + ("@" + when if when else "")] = calc(sim, name, when or year)
    return out


def check(label, situation, year, cause, see=(), forms=("blank", "api", "api3", "cause", "rest", "fix")):
    dropped = set()
    for plural, group in situation.items():
        for d in group.values():
            for n in [n for n in d if n != "members" and (n not in V or PLURAL[V[n].entity.key] != plural)]:
                dropped.add(n); del d[n]
    if dropped:
        label += " [not in this version: " + ", ".join(sorted(dropped)) + "]"
    missing = [n for n in cause if n not in V or not V[n].is_input_variable()]
    make = {"blank": lambda: copy.deepcopy(situation), "api": lambda: api_fill(situation, year), "api3": lambda: api_fill(situation, year, GATE),
            "cause": lambda: api_fill(situation, year, only=cause), "rest": lambda: api_fill(situation, year, list(GATE) + list(cause)),
            "fix": lambda: api_fill(situation, year, plain=False)}
    got = {f: answers(make[f](), list(see), year) for f in forms}
    row = {"id": label, "year": year, "blank": got["blank"]}
    for f in forms[1:]:
        if isinstance(got[f], str) or isinstance(got["blank"], str):
            row[f] = got[f]
        else:
            other = {n: x for n, x in got[f].items() if x != got["blank"][n]}
            row[f] = other if len(set(map(str, other.values()))) != 1 or len(other) < len(got[f]) else "ALL " + str(next(iter(other.values())))
            row[f] = row[f] or "same"
    if missing:
        row["not plain or not here"] = missing
    print("CF " + json.dumps(row, separators=(",", ":")), flush=True)


T0 = time.time()
print("variables", len(V), "plain", sum(v.is_input_variable() for v in V.values()), flush=True)
for name in GATE + ["years_since_us_entry", "is_permanently_and_totally_disabled", "medicaid_ltss_reported_gross_unearned_income", "msp_undated_payment",
                    "medicaid_ltss_initial_determination_explicit_marker", "foreign_housing_deduction"]:
    if name in V:
        print("PLAIN", name, V[name].is_input_variable(), default(V[name]), str(V[name].definition_period), str(V[name].quantity_type), flush=True)
KID = lambda age, **k: {"age": age, "is_tax_unit_dependent": True, **k}
if os.environ.get("SET") == "2":
    import pathlib
    S8 = "medicaid_ltss_home_ownership_share"
    for year in ("2026", "2027"):
        for share, frac in ((1, (1, 2)), (0.5, None), (1, None), (0.3333, (1, 3))):
            you = {"age": 80, "social_security_retirement": 18000, "medicaid_ltss_setting": "INSTITUTIONAL", "medicaid_ltss_home_market_value": 1500000, S8: share}
            if frac:
                you |= {S8 + "_numerator": frac[0], S8 + "_denominator": frac[1]}
            check(f"8 DE single, home 1500000, share {share}, fraction {frac}", one_home({"you": you}, year, "DE"), year, [S8 + "_explicit_marker"], [f"medicaid_ltss_home_equity_eligible@{year}-06", "is_medicaid_ltss_financial_threshold_eligible"])
        check("5 NY wages 60000 no child exclusion 60000", one_home({"you": {"age": 40, "employment_income": 60000}}, year, "NY", {"tax_units": {"foreign_earned_income_exclusion": 60000}}), year, ["foreign_housing_exclusion"], ["income_tax", "aca_ptc"])
        LT = ["medicaid_ltss_reported_gross_unearned_income", "medicaid_ltss_reported_gross_earned_income", "medicaid_ltss_reported_interest_income", "medicaid_ltss_reported_dividend_income"]
        for state, more in (("DE", {}), ("DE", {LT[0]: 24000}), ("DE", {LT[0]: {year + "-06": 2000}}), ("OR", {"taxable_interest_income": 3000}), ("OR", {"taxable_interest_income": 3000, LT[2]: 1200})):
            check(f"4 {state} 80 benefit 48000 institution {more or ''}", one_home({"you": {"age": 80, "social_security_retirement": 48000, "medicaid_ltss_setting": "INSTITUTIONAL", **more}}, year, state), year, LT, [f"medicaid_ltss_{n}_income@{year}-{m}" for n in ("gross_unearned", "interest", "countable") for m in ("06", "07")] + ["is_medicaid_ltss_financial_threshold_eligible"])
    for name, twin in (("employment_income", "employment_income_before_lsr"), ("self_employment_income", "self_employment_income_before_lsr"), ("social_security_retirement", "social_security_retirement_reported")):
        check(f"10 TX 40 {name} 30000 entered for 2024 only", one_home({"you": {"age": 40 if "emp" in name else 70, name: {"2024": 30000}}}, "2026", "TX"), "2026", [twin], [name])
    d = json.loads((pathlib.Path(__file__).resolve().parent / "drawn.json").read_text())
    groups = {k: v for k, v in d["home"].items() if k in ("spm_units", "tax_units", "families")}
    h = dict(d["home"].get("households", {})); state = h.pop("state_name", "TX")
    check("8 the drawn home of the sweep", one_home(d["home"]["people"], d["year"], state, groups, h), d["year"], ["medicaid_ltss_home_ownership_share_explicit_marker"], ["medicaid_ltss_home_equity_eligible"])
    for k, x in ERR.items():
        print("ERR", k, "|", x, flush=True)
    sys.exit(0)
for year in ("2026", "2027"):
    # 1. The three data-year inputs.
    check("1 gate FL 66 wages 10000", one_home({"you": {"age": 66, "employment_income": 10000}}, year, "FL"), year, GATE, ["income_tax", "snap", "social_security_retirement"])
    check("1 gate TX couple 2 kids wages 60000", one_home({"you": {"age": 40, "employment_income": 60000}, "your partner": {"age": 38}, "child1": KID(9), "child2": KID(5)}, year, "TX"), year, GATE, ["income_tax", "ctc", "eitc", "aca_ptc"])
    check("1 gate FL 66 own retirement benefit 20000", one_home({"you": {"age": 66, "employment_income": 10000, "social_security_retirement": 20000}}, year, "FL"), year, GATE, ["income_tax", "social_security"])
    # 2. Montana TANF.
    for kid, k in (("14, asylee, arrived 2025", dict(age=14, immigration_status="ASYLEE", mt_tanf_us_entry_date="2025-07-01")), ("10, citizen", dict(age=10))):
        for since in (None, 5, 4, 12):
            you = {"age": 28, "employment_income": 3400, "weekly_hours_worked_before_lsr": 40, "immigration_status": "ASYLEE", "mt_tanf_us_entry_date": "2014-01-01"}
            if since is not None:
                you["years_since_us_entry"] = since
                if year == "2027" or "asylee" in kid:
                    continue
            check(f"2 MT asylee parent since 2014, child {kid}, years entered: {since}", one_home({"you": you, "child1": KID(**k)}, year, "MT"), year, ["years_since_us_entry"], ["mt_tanf", "snap", "mt_tanf_immigration_status_eligible_person@" + year + "-06"])
    # 3. Ohio HEAP.
    for label, you in (("is_disabled", {"is_disabled": True}), ("is_disabled, entered not permanent", {"is_disabled": True, "is_permanently_and_totally_disabled": False}), ("permanent entered", {"is_disabled": True, "is_permanently_and_totally_disabled": True}), ("not disabled", {})):
        check(f"3 OH Hardin fuel oil, {label}", one_home({"you": {"age": 33, "employment_income": 24100, **you}, "child1": KID(12), "child2": KID(17)}, year, "OH", {"spm_units": {"heating_type": "FUEL_OIL", "heating_expense": 1910}}, {"county": "HARDIN_COUNTY_OH"}), year, ["is_permanently_and_totally_disabled"], ["oh_liheap"])
    # 4. Long-term care, reported incomes.
    LT = ["medicaid_ltss_reported_gross_unearned_income", "medicaid_ltss_reported_gross_earned_income", "medicaid_ltss_reported_interest_income", "medicaid_ltss_reported_dividend_income"]
    SEE = ["medicaid_ltss_gross_unearned_income@" + year + "-06", "medicaid_ltss_countable_income@" + year + "-06", "is_medicaid_ltss_income_eligible@" + year + "-06", "is_medicaid_ltss_financial_threshold_eligible", "is_medicaid_ltss_financial_threshold_eligible@" + year + "-06"]
    for state, more in (("DE", {}), ("FL", {}), ("DE", {"medicaid_ltss_reported_gross_unearned_income": 48000}), ("DE", {"medicaid_ltss_reported_gross_unearned_income": 0})):
        check(f"4 {state} 80 benefit 48000 institution {more or ''}", one_home({"you": {"age": 80, "social_security_retirement": 48000, "medicaid_ltss_setting": "INSTITUTIONAL", **more}}, year, state), year, LT, SEE)
    # 5. Foreign exclusion.
    FE = ["foreign_earned_income_exclusion_amount", "foreign_earned_income_exclusion_allocable_deductions", "foreign_earned_income_exclusion_disallowed_deductions", "foreign_housing_exclusion", "foreign_housing_deduction"]
    for state, wages, kids, amount in (("TX", 30000, 1, 60000), ("FL", 9000, 1, 60000), ("CA", 90000, 2, 60000), ("NY", 60000, 1, 60000), ("TX", 60000, 0, 60000)):
        check(f"5 {state} wages {wages} kids {kids} exclusion {amount}", one_home({"you": {"age": 40, "employment_income": wages}, **{f"child{i}": KID(6) for i in range(kids)}}, year, state, {"tax_units": {"foreign_earned_income_exclusion": amount}}), year, FE, ["income_tax", "aca_ptc", "eitc", "adjusted_gross_income"])
    check("5 each leaf alone, TX 30000", one_home({"you": {"age": 40, "employment_income": 30000}, "child1": KID(6)}, year, "TX", {"tax_units": {"foreign_earned_income_exclusion": 60000}}), year, FE[4:], ["income_tax"], ("blank", "cause"))
    # 6. Medicare Savings Program amount.
    for label, people in (("own", {"you": {"age": 70, "social_security_retirement": 12000, "msp": 2400}}), ("partner's", {"you": {"age": 71, "social_security_retirement": 9000}, "your partner": {"age": 70, "social_security_retirement": 12000, "msp": 2400}}), ("own by month", {"you": {"age": 70, "social_security_retirement": 12000, "msp": {year + "-01": 200}}})):
        check(f"6 TX msp entered, {label}", one_home(people, year, "TX"), year, ["msp_undated_payment", "msp_dated_payment"], ["msp", "medicare_part_d_low_income_subsidy" if "medicare_part_d_low_income_subsidy" in V else "msp"])
    # 7. Continuing long-term care, couple.
    for flag in (False, True, None):
        me = {"age": 80, "social_security_retirement": 18000, "medicaid_ltss_setting": "INSTITUTIONAL", "medicaid_ltss_has_community_spouse": True, "medicaid_ltss_couple_countable_resources_at_first_institutionalization": 100000, "medicaid_ltss_individual_countable_resources": 2000}
        if flag is not None:
            me["medicaid_ltss_is_initial_eligibility_determination"] = flag
        check(f"7 DE couple, initial determination {flag}", one_home({"you": me, "your partner": {"age": 78, "social_security_retirement": 12000, "medicaid_ltss_individual_countable_resources": 60000}}, year, "DE"), year, ["medicaid_ltss_initial_determination_explicit_marker"], SEE[2:4] + ["medicaid_ltss_csra_resource_eligible@" + year + "-06"])
    # 8. Home share: half of a $1,200,000 home.
    for share in (0.5, None):
        check(f"8 DE single, home 1200000, share {share}", one_home({"you": {"age": 80, "social_security_retirement": 18000, "medicaid_ltss_setting": "INSTITUTIONAL", "medicaid_ltss_home_market_value": 1200000, **({"medicaid_ltss_home_ownership_share": share} if share else {})}}, year, "DE"), year, ["medicaid_ltss_home_ownership_share_explicit_marker"], ["medicaid_ltss_home_market_value@" + year + "-06", "medicaid_ltss_home_equity_eligible@" + year + "-06", "is_medicaid_ltss_financial_threshold_eligible"])
    HM = {"medicaid_ltss_home_market_value": 1200000}
    check("8 DE couple, home 1200000, share only for you 5, fraction 3/10", one_home({"you": {"age": 80, "medicaid_ltss_setting": "INSTITUTIONAL", "medicaid_ltss_home_ownership_share": 0.3, "medicaid_ltss_home_ownership_share_numerator": 3, "medicaid_ltss_home_ownership_share_denominator": 10, **HM}, "your partner": {"age": 78, **HM}}, year, "DE"), year, ["medicaid_ltss_home_ownership_share_explicit_marker"], ["medicaid_ltss_home_equity_eligible@" + year + "-06"])
    # Not in the sweep: two adults sent without marital units.
    check("A TX two adults, no marital units sent", one_home({"you": {"age": 40, "employment_income": 50000}, "your partner": {"age": 38, "employment_income": 9000}}, year, "TX", couples=False), year, ["is_separated"], ["filing_status", "income_tax"])
    check("A TX parent and grown child, no marital units sent", one_home({"you": {"age": 48, "employment_income": 50000}, "son": {"age": 22, "employment_income": 3000, "is_tax_unit_dependent": True}}, year, "TX", couples=False), year, ["is_separated"], ["filing_status", "income_tax"])
# 9 to 13: an entry for another year or month, or two units in one run.
KY = {"age": {"2028": 40}, "ky_ui_high_quarter_wages": {"2026": 7000}, "ky_ui_base_period_wages": {"2026": 12000}, "ky_ui_last_two_quarters_wages": {"2026": 1500}, "unemployment_insurance_received_in_prior_benefit_year": {"2026": True}, "unemployment_insurance_prior_weekly_benefit_amount": {"2026": 500}, "unemployment_insurance_insured_wages_since_prior_benefit_year": {"2026": 2499.99}}
for label, people in (("alone", {"you": KY}), ("with a partner who enters nothing", {"you": KY, "your partner": {"age": 38}})):
    check(f"9 KY claim history of 2026 asked for 2028, {label}", one_home(people, "2028", "KY"), "2028", ["unemployment_insurance_received_in_prior_benefit_year"], ["ky_ui_meets_requalifying_test", "ky_ui_monetarily_eligible"])
check("10 NJ disability benefit of 2024 asked for 2026", one_home({"you": {"age": 45, "social_security_disability": {"2024": 18000}}}, "2026", "NJ"), "2026", ["social_security_disability_reported"], ["medicaid_cost_group", "social_security_disability"])
check("11 MD pay entered under 2026-01", one_home({"you": {"age": 35, "employment_income": {"2026-01": 3000}}, "child1": KID(4)}, "2026", "MD"), "2026", ["employment_income_before_lsr"], ["md_ccs_countable_income@2026-07", "employment_income"])


def two(first, second, state, year):
    a, b = one_home(first[0], year, state, first[1]), one_home(second[0], year, state, second[1])
    s = {"people": {**a["people"], **{"other " + p: d for p, d in b["people"].items()}}}
    for plural in ("families", "spm_units", "tax_units", "households", "marital_units"):
        s[plural] = {**a[plural], **{"other " + k: {**d, "members": ["other " + p for p in d["members"]]} for k, d in b[plural].items()}}
    return s


def mn(fees):
    unit = {"spm_unit_pre_subsidy_childcare_expenses": 14470}
    if fees:
        unit["mn_ccap_registration_fee"] = {"2026-01": 50, "2026-03": 0, "2026-06": 20}
    parent = {"age": 30, "employment_income": 18000, "weekly_hours_worked_before_lsr": 40}
    return {"you": parent, "child1": KID(0, childcare_hours_per_day=10, childcare_days_per_week=5)}, {"spm_units": unit}


SEE_MN = ["mn_child_care_subsidies"] + [f"mn_ccap@2026-{m:02d}" for m in (1, 2, 3, 6, 7)]
check("12 MN two families, fees for the first", two(mn(True), mn(False), "MN", "2026"), "2026", ["mn_ccap_registration_fee"], SEE_MN)
check("12 MN one family with fees", one_home(mn(True)[0], "2026", "MN", mn(True)[1]), "2026", ["mn_ccap_registration_fee"], SEE_MN)
wy = lambda **k: ({"you": {"age": 30}}, {"spm_units": k})
SEE_WY = [f"wy_power_resources_eligible@2026-{m:02d}" for m in (7, 8, 9, 10)]
W1 = wy(spm_unit_cash_assets=6000, wy_power_reported_cash_assets={"2026-07": 4000, "2026-08": 6000, "2026-09": 0})
check("13 WY two homes, reports for the first", two(W1, wy(spm_unit_cash_assets=6500), "WY", "2026"), "2026", ["wy_power_reported_cash_assets"], SEE_WY)
check("13 WY one home with reports", one_home(W1[0], "2026", "WY", W1[1]), "2026", ["wy_power_reported_cash_assets"], SEE_WY)
print("homes done, seconds", round(time.time() - T0), flush=True)
for k, x in ERR.items():
    print("ERR", k, "|", x, flush=True)

if os.environ.get("COUNT"):  # how much of what the API is asked for fails
    home = one_home({"you": {"age": 40, "employment_income": 60000}, "your partner": {"age": 38}, "child1": KID(9), "child2": KID(5)}, "2026", "TX")
    for form, s in (("blank", home), ("api", api_fill(home, "2026")), ("fix", api_fill(home, "2026", plain=False))):
        t, sim, bad, n = time.time(), Simulation(situation=s), {}, 0
        for name, v in V.items():
            if v.is_input_variable() or str(v.definition_period) not in ("year", "month", "eternity"):
                continue
            n += 1
            try:
                sim.calculate(name, "2026")
            except Exception as e:
                bad.setdefault(type(e).__name__, []).append(name)
            if time.time() - t > 1500:
                print("COUNT stopped by time", flush=True); break
        print("COUNT", form, "asked", n, "seconds", round(time.time() - t), {k: len(x) for k, x in bad.items()}, {k: x[:6] for k, x in bad.items()}, flush=True)
        big = [x for x in ("household_net_income", "income_tax", "state_income_tax", "snap", "medicaid", "aca_ptc", "eitc", "ctc", "household_benefits", "household_tax", "ssi", "tanf", "spm_unit_net_income") if any(x in y for y in bad.values())]
        print("COUNT", form, "of the best-known outputs these fail:", big, flush=True)
