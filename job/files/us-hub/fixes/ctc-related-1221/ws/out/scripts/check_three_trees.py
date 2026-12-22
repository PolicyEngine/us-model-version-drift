# One household at a time: main, the pull request head and the changed code, for each kind of child, in Utah and under the reforms.
import json, pathlib, subprocess, sys

WS = pathlib.Path(__file__).resolve().parents[2]
REPO = WS / "repo"
MAIN = "2a192a8815411c5eb3128bda29069cfb8ae738d7"
HEAD = "b41a17540bcc90a956b5f4f4d6cde9220ab8ff17"
ON = "2021-01-01.2100-12-31"
P = "gov.irs.credits.ctc."
REFORMS = {
    "none": {},
    "afa": {"gov.contrib.congress.afa.in_effect": {"2025-01-01.2100-12-31": True}},
    "delauro": {
        "gov.contrib.congress.delauro.american_family_act.baby_bonus": {ON: 1700},
        P + "amount.arpa[0].amount": {ON: 3600}, P + "amount.arpa[1].amount": {ON: 3000},
        P + "phase_out.arpa.in_effect": {ON: True}, P + "refundable.fully_refundable": {ON: True},
    },
    "montana": {"gov.contrib.states.mt.ctc.in_effect": {"2023-01-01.2100-12-31": True}},
    "utah": {"gov.contrib.states.ut.ctc.in_effect": {"2026-01-01.2100-12-31": True}},
    "no federal amounts": {P + "amount.base[0].amount": {ON: 0}, P + "amount.adult_dependent": {ON: 0}},
    "hawley": {"gov.contrib.congress.hawley.awra.in_effect": {ON: True}},
}
ITIN = {"ssn_card_type": "OTHER_NON_CITIZEN", "has_tin": True}
NONE = {"ssn_card_type": "NONE", "has_tin": False}
KINDS = {
    "related": {}, "unrelated": {"is_related_to_head_or_spouse": False},
    "related ITIN": ITIN, "unrelated ITIN": {**ITIN, "is_related_to_head_or_spouse": False},
    "related no TIN": NONE, "unrelated no TIN": {**NONE, "is_related_to_head_or_spouse": False},
    "related, card NONE, has_tin not entered": {"ssn_card_type": "NONE"},
}
FILERS = {"citizen": {}, "ITIN filer": ITIN, "no TIN filer": NONE}
CASES = []


def add(reform, state, years, wages, ages, kinds, filers, names, **tax_unit):
    for year in years:
        for wage in wages:
            for age in ages:
                for kind in kinds:
                    for filer in filers:
                        CASES.append((reform, state, year, wage, age, kind, filer, names, tax_unit))


U = ["ut_ctc_potential", "ut_total_dependents", "ctc_value"]
F = ["ctc_qualifying_children", "ctc", "refundable_ctc", "income_tax"]
add("none", "UT", (2024, 2025, 2026), (40_000,), (0, 2, 5, 6, 10, 17), KINDS, FILERS, U)
add("utah", "UT", (2026,), (20_000, 60_000), (2, 10, 17), KINDS, ("citizen", "ITIN filer"), ["ut_ctc_eligible_children", "ut_ctc_potential", "ut_refundable_ctc"])
for reform in ("afa", "delauro"):
    add(reform, "TX", (2024, 2025, 2026), (40_000, 200_000), (0, 10, 16, 17), KINDS, ("citizen", "ITIN filer"), F)
    add(reform, "UT", (2024, 2025, 2026), (40_000,), (2,), KINDS, ("citizen", "ITIN filer"), ["ctc", "ut_ctc_potential", "ut_total_dependents", "state_income_tax"])
add("montana", "MT", (2023, 2025), (30_000,), (3, 16, 17), KINDS, ("citizen", "ITIN filer"), ["ctc_qualifying_children", "mt_ctc_qualifying_children", "mt_ctc"])
add("no federal amounts", "UT", (2025,), (40_000,), (2,), KINDS, ("citizen", "ITIN filer"), U)
add("hawley", "TX", (2025,), (40_000,), (10,), ("related", "unrelated"), ("citizen",), ["american_worker_tax_rebate", "income_tax"])
# Amounts in the description.
add("none", "OR", (2024,), (40_000,), (10,), ("related", "unrelated"), ("citizen",), ["or_federal_tax_liability_subtraction", "premium_tax_credit", "income_tax", "state_income_tax"])
add("none", "OR", (2024,), (40_000,), (10,), ("unrelated",), ("citizen",), ["or_federal_tax_liability_subtraction", "premium_tax_credit", "income_tax", "state_income_tax"], takes_up_aca_if_eligible=False)
for state in ("AL", "MO", "IA", "LA"):
    add("none", state, (2021, 2024) if state in ("AL", "MO") else (2020, 2021), (20_000, 40_000), (10,), ("unrelated",), ("citizen",), ["income_tax", "state_income_tax"])
add("none", "PR", (2025,), (40_000,), (10, 17), ("related", "unrelated"), ("citizen",), ["pr_refundable_ctc"])
add("none", "MT", (2022, 2023), (40_000, 90_000), (10,), ("unrelated",), ("citizen",), ["income_tax", "state_income_tax"])
add("none", "MT", (2022, 2023), (90_000,), (10,), ("unrelated",), ("citizen",), ["income_tax", "state_income_tax"], itemize_big=True)


def key(case):
    return json.dumps([*case[:7], case[8]])


def work(tree):
    from policyengine_core.reforms import Reform
    import policyengine_us
    assert policyengine_us.__file__.startswith(tree), policyengine_us.__file__
    from policyengine_us import CountryTaxBenefitSystem, Simulation
    plain = CountryTaxBenefitSystem()
    groups = {}
    for case in CASES:
        groups.setdefault((case[0], case[2], tuple(case[7])), []).append(case)
    out = {}
    for (reform, year, names), cases in groups.items():
        s = {k: {} for k in ("people", "tax_units", "spm_units", "families", "marital_units", "households")}
        y = lambda d: {k: {year: v} for k, v in d.items()}
        base = {"is_related_to_head_or_spouse": True, "ssn_card_type": "CITIZEN", "has_tin": True, "employment_income": 0, "is_tax_unit_head": False, "is_tax_unit_dependent": False, "charitable_cash_donations": 0, "takes_up": True}
        base.pop("takes_up")
        for n, (_, state, _, wages, age, kind, filer, _, extra) in enumerate(cases):
            big = {"charitable_cash_donations": 20_000} if extra.get("itemize_big") else {}
            s["people"][f"f{n}"] = y({**base, "age": 35, "is_tax_unit_head": True, "employment_income": wages, **FILERS[filer], **big})
            child = {**base, "age": age, "is_tax_unit_dependent": True, **KINDS[kind]}
            s["people"][f"c{n}"] = y(child)
            both = [f"f{n}", f"c{n}"]
            s["tax_units"][f"t{n}"] = {"members": both, "takes_up_aca_if_eligible": {year: extra.get("takes_up_aca_if_eligible", True)}}
            for entity in ("spm_units", "families"):
                s[entity][f"e{n}"] = {"members": both}
            for m in both:
                s["marital_units"][m] = {"members": [m]}
            s["households"][f"h{n}"] = {"members": both, "state_code": {year: state}}
        change = REFORMS[reform]
        sim = Simulation(situation=s, reform=Reform.from_dict(change, country_id="us")) if change else Simulation(situation=s, tax_benefit_system=plain)
        for name in names:
            if name not in sim.tax_benefit_system.variables:
                values = [None] * len(cases)
            else:
                values = sim.calculate(name, year)
                if sim.tax_benefit_system.get_variable(name).entity.key == "person":
                    values = sim.map_result(values, "person", "tax_unit")
                values = [round(float(v), 2) for v in values]
            for case, value in zip(cases, values):
                out.setdefault(key(case), {})[name] = value
    print("RESULT" + json.dumps(out))


if sys.argv[1:2] == ["work"]:
    work(sys.argv[2])
    sys.exit()
CORE = next(p for p in sys.path if "runtime/core" in p)
trees = {"after": REPO}
for name, sha in (("main", MAIN), ("head", HEAD)):
    trees[name] = WS / f"tmp/check-{name}"
    trees[name].mkdir(parents=True)
    subprocess.run(["bash", "-c", f"git -C {REPO} archive {sha} policyengine_us pyproject.toml | tar -x -C {trees[name]}"], check=True)
code = "import sys,runpy; core,tree,script=sys.argv[1:]; sys.path[:0]=[core,tree]; sys.argv=[script,'work',tree]; runpy.run_path(script, run_name='__main__')"
jobs = {n: subprocess.Popen([sys.executable, "-I", "-B", "-c", code, CORE, str(t), __file__], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for n, t in trees.items()}
got = {}
for name, job in jobs.items():
    text, err = job.communicate()
    if "RESULT" not in text:
        print(name, text[-2000:], err[-4000:])
        sys.exit(1)
    got[name] = json.loads(text.split("RESULT")[1])
(WS / "out/repair-data").mkdir(exist_ok=True)
(WS / "out/repair-data/check_three_trees.json").write_text(json.dumps(got))
print("order: main | head | after")
last = None
for case in CASES:
    k = key(case)
    rows = {n: (got["main"][k][n], got["head"][k][n], got["after"][k][n]) for n in case[7]}
    group = (case[0], case[1], case[2], case[3])
    if group != last:
        print(f"\n## reform {case[0]}, {case[1]}, {case[2]}, wages {case[3]}")
        last = group
    print(f"  age {case[4]} | {case[5]} | {case[6]} {case[8] or ''} | " + "; ".join(f"{n} {a:g}|{b:g}|{c:g}" if None not in (a, b, c) else f"{n} missing" for n, (a, b, c) in rows.items()))

# An independent count for Utah: right age, the child has a taxpayer number, and so does the filer.
bad = 0
for case in CASES:
    if case[0] == "none" and case[1] == "UT":
        low, high = (1, 3) if case[2] == 2024 else (0, 5)
        has = "no TIN" not in case[5] and case[6] != "no TIN filer"
        want = 1000.0 * (low <= case[4] <= high and has)
        if got["after"][key(case)]["ut_ctc_potential"] != want:
            bad += 1
            print("Utah mismatch", key(case), got["after"][key(case)], want)
print("Utah cases that differ from the rule worked out separately:", bad)
