"""Maine child care households with main's files and with the files as they are now."""
import json, os, pathlib, subprocess, sys

REPO = pathlib.Path(__file__).resolve().parent / "repo"
OLD = pathlib.Path(__file__).resolve().parent / "versions/main"
V = "policyengine_us/variables/gov/states/me/dhhs/ccap/"
FILES = [V + "copay/me_ccap_parent_fee.py", V + "eligibility/me_ccap_income_eligible.py", V + "income/me_ccap_countable_income.py", V + "income/me_ccap_smi.py",
         "policyengine_us/parameters/gov/states/me/dhhs/ccap/income/smi_limit.yaml"]


def child():
    from policyengine_us import Simulation

    def case(year, people, size=None, care=0, state="ME"):
        names = list(people)
        unit = {"members": names}
        if size:
            unit["spm_unit_size"] = {year: size}
        if care:
            unit["spm_unit_pre_subsidy_childcare_expenses"] = {year: care}
        return {"people": people, "spm_units": {"u": unit}, "tax_units": {"u": {"members": names}}, "families": {"u": {"members": names}},
                "households": {"u": {"members": names, "state_code": {year: state}, "county_str": {year: "CUMBERLAND_COUNTY_ME"}}}}

    def parent(year, wage):
        return {"age": {year: 32}, "weekly_hours_worked_before_lsr": {year: 40}, "employment_income": {year: wage}}

    def kid(year):
        return {"age": {year: 4}, "is_tax_unit_dependent": {year: True}, "immigration_status": {year: "CITIZEN"},
                "childcare_hours_per_day": {year: 8}, "childcare_days_per_week": {year: 5}}

    def earners(year, *wages):
        return {f"p{i}": {"age": {year: 35}, "employment_income": {year: w}} for i, w in enumerate(wages)}

    def pair(year, wage):
        return case(year, {"parent": parent(year, wage), "child": kid(year)}, care=15_000)

    E, F, A, OK = "me_ccap_income_eligible", "me_ccap_parent_fee", "me_ccap", "me_ccap_eligible"
    rows = [
        ("two people, $30,000, 2023", pair(2023, 30_000), [(E, "2023-01"), (OK, "2023-01"), (OK, "2023-12"), (A, 2023)]),
        ("two people, $62,000, June 2023", pair(2023, 62_000), [(E, "2023-06"), (OK, "2023-06"), (A, "2023-06")]),
        ("two people, $75,000, 2024", pair(2024, 75_000), [(E, "2024-06"), (E, "2024-07"), (A, "2024-06"), (A, "2024-07"), (F, "2024-07"), (A, 2024)]),
        ("two people, $85,000, 2024", pair(2024, 85_000), [(E, "2024-06"), (E, "2024-07")]),
        ("two people, $47,000, 2019", case(2019, earners(2019, 47_000), 2), [(E, "2019-09"), (E, "2019-11"), (E, "2019-12")]),
        ("two people, $49,000, 2019", case(2019, earners(2019, 49_000), 2), [(E, "2019-09"), (E, "2019-11"), (E, "2019-12")]),
        ("two people, $46,000, 2016", case(2016, earners(2016, 46_000), 2), [(E, "2016-01"), (E, "2016-06")]),
        ("two people, $40,000, 2016", case(2016, earners(2016, 40_000), 2), [(E, "2016-01"), (E, "2016-06")]),
        ("two people, $103,718.70, 2026", pair(2026, 103_718.70), [(E, "2026-09"), (E, "2026-10"), (A, "2026-10")]),
        ("two people, $103,718.71, 2026", pair(2026, 103_718.71), [(E, "2026-10"), (A, "2026-10")]),
        ("two people, $103,719, 2026", pair(2026, 103_719), [(E, "2026-10"), (A, "2026-10")]),
        ("two people, $100,355.25, 2026", pair(2026, 100_355.25), [(E, "2026-09"), (A, "2026-09")]),
        ("two people, $100,355.26, 2026", pair(2026, 100_355.26), [(E, "2026-09"), (A, "2026-09")]),
        ("five people, $176,931.90, October 2026", case(2026, earners(2026, 176_931.90), 5), [(E, "2026-10")]),
        ("five people, $176,931.91, October 2026", case(2026, earners(2026, 176_931.91), 5), [(E, "2026-10")]),
        ("seven people, $100,000 + $99,234.68, May 2026", case(2026, earners(2026, 100_000, 99_234.68), 7), [(E, "2026-05"), (E, "2026-10")]),
        ("seven people, $100,000 + $99,234.69, May 2026", case(2026, earners(2026, 100_000, 99_234.69), 7), [(E, "2026-05"), (E, "2026-10")]),
        ("eight people, $100,000 + $103,662.12, May 2026", case(2026, earners(2026, 100_000, 103_662.12), 8), [(E, "2026-05"), (E, "2026-10")]),
        ("eight people, $100,000 + $103,662.13, May 2026", case(2026, earners(2026, 100_000, 103_662.13), 8), [(E, "2026-05"), (E, "2026-10")]),
        ("eight people, $210,487.95, 2026", case(2026, earners(2026, 210_487.95), 8), [(E, "2026-09"), (E, "2026-10")]),
        ("two people, $32,113.67, January 2026", case(2026, earners(2026, 32_113.67), 2), [(F, "2026-01")]),
        ("two people, $32,113.68, January 2026", case(2026, earners(2026, 32_113.68), 2), [(F, "2026-01")]),
        ("two people, $32,113.69, January 2026", case(2026, earners(2026, 32_113.69), 2), [(F, "2026-01")]),
        ("two people, $45,272 and SSI of $994 a month, January 2026",
         case(2026, {"parent": {"age": {2026: 32}, "employment_income": {2026: 45_272}}, "child": {"age": {2026: 4}, "ssi": {"2026-01": 994}}}), [(F, "2026-01")]),
        ("four people, $62,400 + $52,000, January 2026", case(2026, earners(2026, 62_400, 52_000), 4), [(F, "2026-01")]),
        ("four people, one wage of $114,400, January 2026", case(2026, earners(2026, 114_400), 4), [(F, "2026-01")]),
        ("four people, $300,000 less a loss of $185,600, January 2026",
         case(2026, {"p": {"age": {2026: 35}, "employment_income": {2026: 300_000}, "self_employment_income": {2026: -185_600}}}, 4), [(F, "2026-01")]),
        ("three people, $31,200 + $72,800, January 2026", case(2026, earners(2026, 31_200, 72_800), 3), [(F, "2026-01")]),
    ]
    found = {}
    for name, situation, wanted in rows:
        sim = Simulation(situation=situation)
        for variable, period in wanted:
            found[f"{name} | {variable} | {period}"] = float(sim.calculate(variable, period).sum())
    sim = Simulation(situation=case(2026, earners(2026, 32_113.68), 2))
    share = sim.calculate("me_ccap_countable_income", "2026-01").sum() / sim.calculate("me_ccap_smi", "2026-01").sum()
    found["two people, $32,113.68, share of the median less 40%, times 10^16 | - | 2026-01"] = float(share - 0.4) * 1e16
    print("FOUND" + json.dumps(found))


def main():
    now = {name: (REPO / name).read_bytes() for name in FILES}
    results = {}
    for label in ("main", "now"):
        for name in FILES:
            (REPO / name).write_bytes((OLD / pathlib.Path(name).name).read_bytes() if label == "main" else now[name])
        code = f"import sys,runpy; sys.path[:0]={sys.path[:2]!r}; sys.argv=['households.py','child']; runpy.run_path({str(pathlib.Path(__file__).resolve())!r}, run_name='__main__')"
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
        line = next((l for l in done.stdout.splitlines() if l.startswith("FOUND")), None)
        if line is None:
            print(label, "failed", done.stderr[-2500:])
            results[label] = {}
            continue
        results[label] = json.loads(line[5:])
    print(f"{'household | amount | period':95} {'main':>12} {'now':>12}")
    for key in results["now"]:
        print(f"{key:95} " + " ".join(f"{results[l].get(key, float('nan')):12.4f}" for l in ("main", "now")))
    sys.exit(0 if all(results.values()) else 1)


child() if len(sys.argv) > 1 and sys.argv[1] == "child" else main()
