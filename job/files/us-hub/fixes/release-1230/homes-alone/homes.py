"""Each named household in a simulation of its own: before its change, with its change, and on main now. Synthetic households only.

On a GitHub runner this file fetches the commits and starts itself once for each commit; in that second role it calculates."""
import concurrent.futures, json, os, subprocess, sys

MAIN = "3635258fc97148e1c5beba3d415a93ef9e236e7d"
CHANGES = {  # change: (the commit before it on main, its own commit on main)
    13351: ("bb65f3299f2d394bbd9fa65bbffcdb965125ffa8", "d2f453d27132e1592efa96a54a5b955fc5c3641d"),
    11415: ("f990c175027b084389fec698a083ced134f13732", "62c637a6d1cc3a1ccf1e13db51ec5d13be38840f"),
    13248: ("fdd562c4d83bc27d2ca88ee546af39d9755eb7d9", "dcee96de5c67bae12d63a5778285944d425d07ea"),
    11568: ("d04316e9c753c355f8d5df873221dae4ccab9241", "c1d3b25fb2a5e87e8c3e84007e9b8fc42e02449c"),
    11527: ("6b9071f983e08f46d94025c56415323e64bfef15", "e6bf5f61c6b79e65b1c326cd1867719dd64b3497"),
    11423: ("69521cdee28ed523e590c7259312785340b0206c", "49802224ec3f9c0ff7a8d94b02d24d8abb36c24f"),
    13367: ("e5f43891108ddefe07fde9817f33979efeea7ca3", "c966ad4119d2e1084b0643483e642dd30e206bd5"),
    13368: ("0cc4dfbe002677bb1036178bc8d769dbb07a2c5e", "9ab59400236430fb057081e6eff39af398fb8da7"),
    13358: ("029c85d9354ce7836f4b407134e5334f58b7ff99", "f990c175027b084389fec698a083ced134f13732"),
    11538: ("189084d0855bf8452ae52dbed23cc8a5ae399264", "f55396d443de663e1adb89bf3eb2b28da8c88792"),
    11305: ("ef7a17f70f204b50a2faabc86fedf88c5f4ed8dd", "e3df038944749bbd9909b940586d7a988bc6c072"),
    13169: (MAIN, "27c939ddd2891b99d6caaf28f894f737e65e1fe2"),
}
TREES = "/w/homes-trees"


def months(y, x):
    return {f"{y}-{m:02}": v for m, v in enumerate(x if isinstance(x, list) else [x] * 12, 1)}


def home(y, people, state, hh=None, spm=None, tax=None, marital=None, families=True):
    """people: list of entries for each person. tax and marital: lists of member numbers. marital=None leaves the group out."""
    def dated(entries):
        return {k: v if isinstance(v, dict) else {str(y): v} for k, v in entries.items()}
    ids = [f"p{i}" for i in range(len(people))]
    s = {"people": dict(zip(ids, map(dated, people))),
         "households": {"h": {"members": ids, **dated({"state_code": state, **(hh or {})})}},
         "spm_units": {"s": {"members": ids, **dated(spm or {})}},
         "tax_units": {f"t{n}": {"members": [ids[i] for i in g]} for n, g in enumerate(tax or [range(len(ids))])},
         "families": {"f": {"members": ids}}}
    if marital is not None:
        s["marital_units"] = {f"m{n}": {"members": [ids[i] for i in g]} for n, g in enumerate(marital)}
    return s


def beside(first, second):
    """Two homes in one simulation; the first one stays household number 0."""
    out = {}
    for tag, s in (("a", first), ("b", second)):
        for entity, groups in s.items():
            for name, entries in groups.items():
                e = dict(entries)
                if "members" in e:
                    e["members"] = [tag + m for m in e["members"]]
                out.setdefault(entity, {})[tag + name] = e
    return out


def homes():
    """name: (change, year, situation, output, On main in the table, With the change in the table)"""
    H, W, D = {}, "employment_income_before_lsr", "is_tax_unit_dependent"

    # Michigan. The fee is $0 with the change, so each home also runs with the adult enrolled, where the fee stays.
    for tag, takes, after in (("declines", False, 0), ("enrolled, control", True, None)):
        T = {"takes_up_medicaid_if_eligible": takes}
        H[f"MI single 35, $17,496 wages, {tag}"] = (13351, 2023, home(2023, [{"age": 35, W: 17496, **T}], "MI", marital=[[0]]),
            "mi_healthy_michigan_contribution", 349.92, 349.92 if after is None else after)
        H[f"MI retiree 70 on $24,000 Social Security, spouse 60 {tag}"] = (13351, 2023, home(2023, [
            {"age": 70, "social_security_retirement": 24000}, {"age": 60, **T}], "MI", marital=[[0, 1]]),
            "mi_healthy_michigan_contribution", 480, 480 if after is None else after)

    # D.C. child care: a tax head of 55 without wages, a grown dependent who is the toddler's parent, and the toddler.
    for tag, extra in (("with a disability", {"is_disabled": True}), ("with $7,200 disability insurance", {"social_security_disability": 7200})):
        zero = {"social_security_retirement": 0, "social_security_disability": 0}
        H[f"DC dependent parent 25 {tag}, toddler 1"] = (11415, 2026, home(2026, [
            {"age": 55, "person_id": 1, D: False, **zero},
            {"age": 25, "person_id": 2, D: True, **zero, **extra},
            {"age": 1, "person_id": 3, "parent_1_id": 2, D: True, **zero,
             "dc_ccsp_childcare_provider_category": months(2026, "CHILD_CENTER"),
             "dc_ccsp_schedule_type": months(2026, "FULL_TIME_TRADITIONAL"),
             "childcare_attending_days_per_month": 10}],
            "DC", spm={"spm_unit_pre_subsidy_childcare_expenses": 36000}, marital=[[0], [1], [2]]),
            "dc_ccsp", 0, 11838)

    H["DC grandparent 69 without an SSI entry, child 9"] = (13248, 2026, home(2026, [
        {"age": 69, "person_id": 101, D: False, "is_related_to_head_or_spouse": True, "bank_account_assets": 0, W: 0},
        {"age": 9, "person_id": 102, D: True, "is_related_to_head_or_spouse": True, "bank_account_assets": 0, W: 0}],
        "DC", marital=[[0], [1]]), "dc_tanf", 7548, 6048)

    # Roles in the tax unit: each home by itself, and beside a home that enters both roles.
    lone = home(2027, [{"age": 38, W: 179000}], "FL")
    parent = home(2025, [{"age": 39, W: 150000, "is_tax_unit_head": True}, {"age": 7}], "NV")
    def other(y):
        return home(y, [{"age": 41, W: 90000, "is_tax_unit_head": True}, {"age": 10, D: True}], "NV")
    H["FL lone adult 38, $179,000 wages, no roles, by itself"] = (13169, 2027, lone, "income_tax", 21159, 31335)
    H["FL lone adult 38, beside a home that enters both roles"] = (13169, 2027, beside(lone, other(2027)), "income_tax", 21159, 31335)
    H["NV parent 39 entered as head, child 7 without a flag, by itself"] = (13169, 2025, parent, "income_tax", 25067, 19238)
    H["NV parent 39 and child 7, beside a home that enters both roles"] = (13169, 2025, beside(parent, other(2025)), "income_tax", 25067, 19238)

    H["WI parent 35, child 5, disability insurance from July"] = (11568, 2026, home(2026, [
        {"age": 35, "person_id": 1, W: 0, "weekly_hours_worked_before_lsr": 0, "social_security_disability": 4800,
         "social_security_disability_entitlement_year": 2026, "social_security_disability_entitlement_month": 7},
        {"age": 5, "person_id": 2, "parent_1_id": 1, W: 0, "weekly_hours_worked_before_lsr": 0}],
        "WI", marital=[[0], [1]]), "wi_works", 7836, 3918)

    H["FL parent 34, child 7, paid-off home, $900 property tax"] = (11527, 2026, home(2026, [
        {"age": 34, "real_estate_taxes": 900}, {"age": 7}], "FL", hh={"tenure_type": "OWNED_OUTRIGHT"}), "fl_tca", 2892, 1896)

    def ky(ages, pay, ssi, care):
        people = []
        for i, a in enumerate(ages):
            p = {"age": a, "tanf_gross_earned_income": months(2026, pay if i == 0 else 0), "tanf_gross_unearned_income": months(2026, 0),
                 "ssi": months(2026, ssi if i == 1 else 0), D: i > 1}
            if i == 0:
                p[W] = 12 * pay
            if i == 1 and care:
                p.update(care_expenses=12 * care, is_incapable_of_self_care=True)
            people.append(p)
        return home(2026, people, "KY", marital=[[0, 1], *[[i] for i in range(2, len(ages))]])
    one, cent = ky((35, 36), 510, 0, 0), ky((35, 38, 5), 515, .01, 120)
    H["KY couple 35 and 36, $510 a month, by itself"] = (11423, 2026, one, "ky_ktap", None, None)
    H["KY couple 35 and 36, beside a home that enters care costs"] = (11423, 2026, beside(one, cent), "ky_ktap", None, None)
    H["KY couple 35 and 38, child 5, one cent of SSI, $120 care a month"] = (11423, 2026, cent, "ky_ktap", 3075.60, 2481.60)

    H["NY parent 38 on $19,200, child 6 with $3,600 SSI"] = (13367, 2026, home(2026, [
        {"age": 38, "employment_income": 19200, "person_id": 1, "ssi": months(2026, 0),
         "ssi_federal_living_arrangement": months(2026, "OWN_HOUSEHOLD")},
        {"age": 6, "employment_income": 0, "person_id": 2, "parent_1_id": 1, "ssi": months(2026, 300), "is_disabled": True,
         "meets_ssi_disability_criteria": True, "ssi_federal_living_arrangement": months(2026, "CHILD_IN_PARENTAL_HOUSEHOLD")}],
        "NY", spm={"heating_type": "NATURAL_GAS", "gas_expense": 1200, "snap": 0, "tanf": 0}, marital=[[0], [1]]), "ny_heap", 461, 496)

    def ak(ids):
        people = [{"age": 40, W: 36000, "is_full_time_student": False}, {"age": 62, W: 24000, "is_full_time_student": False},
                  {"age": 4, W: 0, "is_full_time_student": False, "ak_ccap_provider_type": "LICENSED_HOME", "ak_ccap_care_schedule": "FT_MONTH"}]
        for i, p in enumerate(people):
            p.update(social_security_retirement=0, taxable_pension_income=0, child_support_expense=0, is_surviving_spouse=False)
            if ids:
                p["person_id"] = 21 + i
        if ids:
            people[2]["parent_1_id"] = 21
        return home(2026, people, "AK", hh={"county_str": "ANCHORAGE_MUNICIPALITY_AK"},
                    spm={"spm_unit_pre_subsidy_childcare_expenses": 8400}, tax=[[0, 2], [1]], marital=[[0], [1], [2]])
    H["AK parent 40, relative 62, child 4, no IDs, by itself"] = (13368, 2026, ak(False), "ak_child_care_subsidies", None, None)
    H["AK parent 40, relative 62, child 4, beside a home with IDs"] = (13368, 2026, beside(ak(False), ak(True)), "ak_child_care_subsidies", None, None)

    kids = []
    for age, bill in ((0, 0), (3, 0), (8, None)):
        k = {"age": age, "vt_ccfap_provider_type": months(2026, "LICENSED_CENTER"), "childcare_hours_per_week": 35}
        if bill is not None:
            k["pre_subsidy_childcare_expenses"] = bill
        kids.append(k)
    H["VT parent 35, two children in free care, third bill omitted"] = (13358, 2026, home(2026,
        [{"age": 35, "employment_income": 24000}, *kids], "VT", marital=[[0], [1], [2], [3]]), "household_child_care_subsidies", 67860, 19292)

    for tag, extra in (("SSI entered as 0", {"ssi": months(2023, 0)}), ("SSI left out", {})):
        H[f"MO blind 75 at home, $2,000.01 of assets, {tag}"] = (11538, 2023, home(2023, [
            {"age": 75, "is_blind": True, "mo_ssp_living_arrangement": months(2023, "SAB"), "ssi_countable_resources": 2000.01, **extra}],
            "MO", marital=[[0]]), "mo_ssp", 0, 9234)

    for y in (2026, 2027):
        H[f"TX 70, $80,000 wages, $30,000 Social Security, {y}"] = (11305, y, home(y, [
            {"age": 70, W: 80000, "social_security_retirement": 30000, "traditional_403b_contributions_desired": 39000,
             "retirement_plan_sponsor_prior_year_fica_wages": 160000}], "TX", marital=[[0]]), "household_net_income", None, None)
    return H


MORE = {11305: ["traditional_403b_contributions", "income_tax", "adjusted_gross_income"], 13358: ["vt_ccfap", "vt_child_care_subsidies", "household_net_income"], 13248: ["ssi"], 11538: ["ssi"],
        11423: ["ky_ktap_incapacitated_adult_care_disregard"], 13351: ["tax_unit_medicaid_income_level"], 13368: ["ak_ccap_copay"],
        13169: ["is_tax_unit_head", "is_tax_unit_dependent", "is_tax_unit_spouse"], 13367: ["ny_heap_household_size"], 11415: ["ssi"]}


def calculate(wanted):
    import importlib.metadata
    import numpy as np
    import policyengine_core, policyengine_us
    from policyengine_us import Simulation
    print("package", policyengine_us.__file__, "core", policyengine_core.__file__, flush=True)
    for name, (change, y, situation, output, _, _) in homes().items():
        if wanted and change not in wanted:
            continue
        row = {"home": name}
        try:
            from policyengine_us.system import system
            known = system.variables
            made, absent = set(), set()
            for groups in situation.values():
                for entries in groups.values():
                    for v in [v for v in entries if v != "members"]:
                        if v not in known:
                            absent.add(v)
                            del entries[v]
                        elif known[v].formulas or getattr(known[v], "adds", None) or getattr(known[v], "subtracts", None):
                            made.add(v)
            row.update(calculated_entries=sorted(made), not_known_here=sorted(absent))
            sim = Simulation(situation=situation)

            def value(v):
                periods = [f"{y}-{m:02}" for m in range(1, 13)] if known[v].definition_period == "month" else [str(y)]
                return float(sum(np.asarray(sim.calculate(v, p, map_to="household"), dtype=float)[0] for p in periods))
            row["value"] = value(output)
            for v in MORE.get(change, []):
                if v in known:
                    row.setdefault("more", {})[v] = round(value(v), 4)
        except Exception as error:
            row["error"] = f"{type(error).__name__}: {error}"[:600]
        print("ROW " + json.dumps(row), flush=True)


def drive():
    core = next(p for p in sys.path if "/runtime/core-" in p)
    here = os.path.abspath(sys.argv[0])
    jobs = [("main", MAIN, [])]
    for change, (old, new) in CHANGES.items():
        jobs += [("before", old, [change]), ("change", new, [change])]
    run = lambda *c: subprocess.run(c, check=True)
    run("git", "init", "-q", TREES)
    for sha in dict.fromkeys(sha for _, sha, _ in jobs):
        for tried in range(3):
            if not subprocess.run(["git", "-C", TREES, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
                break
        run("git", "-C", TREES, "worktree", "add", "-q", "--detach", f"{TREES}-{sha[:10]}", sha)

    def one(job):
        label, sha, wanted = job
        tree = f"{TREES}-{sha[:10]}"
        code = f"import sys, runpy\nsys.path[:0] = [{core!r}, {tree!r}]\nsys.argv = [{here!r}, 'calculate', {json.dumps(wanted)!r}]\nrunpy.run_path({here!r}, run_name='__main__')"
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], cwd=tree, capture_output=True, text=True)
        head = subprocess.run(["git", "-C", tree, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        print(f"##### {label} {head} {wanted or 'all'} rc {done.returncode}\n{done.stdout}{done.stderr[-1500:] if done.returncode else ''}", flush=True)
        assert head == sha
        return [(label, json.loads(line[4:])) for line in done.stdout.splitlines() if line.startswith("ROW ")]

    values = {}
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for rows in pool.map(one, jobs):
            for label, row in rows:
                values.setdefault(row["home"], {})[label] = row.get("value", row.get("error"))
    print("\nchange | home | table: on main | table: with the change | by itself before | by itself with the change | by itself on main now")
    for name, (change, _, _, _, old, new) in homes().items():
        v = values.get(name, {})
        print(" | ".join(str(x if not isinstance(x, float) else round(x, 2)) for x in (change, name, old, new, v.get("before"), v.get("change"), v.get("main"))), flush=True)


if len(sys.argv) > 1 and sys.argv[1] == "calculate":
    calculate(json.loads(sys.argv[2]))
else:
    drive()
