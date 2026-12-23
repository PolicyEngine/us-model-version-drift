"""Shared pieces for an independent check of any_month: a clean main tree, child processes, and made-up households."""
import os, pathlib, shutil, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
WS = HERE.parents[1]
REPO = WS / "repo"
CORE = WS.parents[2] / "runtime/core-3.49.37"
OUT = HERE / "logs"
TMP = pathlib.Path(os.environ.get("TMPDIR", "/tmp"))
BASE = TMP / "chk-main"
RULES = {
    "any": ["is_acp_eligible", "is_lifeline_eligible", "part_d_lis_deemed_eligible", "az_property_tax_credit_eligible", "is_ca_cvrp_increased_rebate_eligible",
            "ca_care_categorically_eligible", "ct_ceap_categorically_eligible", "dc_liheap_eligible", "dc_disabled_exclusion_subtraction", "id_liheap_income_eligible",
            "il_ihwap_categorically_eligible", "in_eap", "la_liheap_matrix_amount", "nm_liheap", "pell_grant_simplified_formula_applies"],
    "june": ["hi_liheap_disabled_member", "hi_liheap_eligible"],
    "january": ["ny_heap_categorically_eligible", "ny_heap_is_excluded_person"],
}


def git(*args, cwd=REPO):
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True).stdout


def worktree(path):
    if not path.exists():
        git("worktree", "add", "--detach", str(path), "HEAD")
    return path


def touched():
    git("add", "-A", "-N", ".")
    return git("diff", "--name-only", "HEAD").split()


def with_change(path):
    worktree(path)
    for name in touched():
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / name, path / name)
    return path


def child(tree, script, *args, log):
    code = (f"import sys, runpy; sys.path[:0] = [{str(CORE)!r}, {str(tree)!r}, {str(HERE)!r}]; "
            f"sys.argv = {[str(script), *map(str, args)]!r}; runpy.run_path({str(script)!r}, run_name='__main__')")
    return subprocess.Popen([sys.executable, "-I", "-B", "-c", code], cwd=str(tree), stdout=open(log, "w"), stderr=subprocess.STDOUT)


def run_all(jobs, at_once):
    """jobs: (name, tree, script, args). Returns {name: (exit code, seconds)}."""
    import time

    OUT.mkdir(parents=True, exist_ok=True)
    running, waiting, codes = [], list(jobs), {}
    while running or waiting:
        while waiting and len(running) < at_once:
            name, tree, script, args = waiting.pop(0)
            running.append((name, child(tree, script, *args, log=OUT / f"{name}.log"), time.time()))
        for item in [r for r in running if r[1].poll() is not None]:
            running.remove(item)
            codes[item[0]] = (item[1].returncode, round(time.time() - item[2]))
            print(item[0], "exit", *codes[item[0]], "s", flush=True)
        time.sleep(1)
    return codes


FOCUS = ["AZ", "CA", "CT", "DC", "HI", "ID", "IL", "IN", "LA", "NM", "NY", "CA", "HI", "NY"]
REST = ["AK", "AL", "CO", "FL", "GA", "KS", "KY", "MA", "MN", "MO", "NC", "NJ", "OH", "OK", "OR", "PA", "PR", "TX", "VA", "WA", "WI"]


def households(count, seed, year):
    """A situation of random homes. Every value holds for the whole year."""
    import random

    rng = random.Random(seed)
    s = dict(people={}, tax_units={}, spm_units={}, families={}, marital_units={}, households={})
    y = lambda value: {str(year): value}
    for h in range(count):
        state = rng.choice(FOCUS) if rng.random() < 0.75 else rng.choice(REST)
        home = []
        for u in range(rng.choice([1, 1, 1, 1, 1, 2])):
            key = f"{h}_{u}"
            kind = rng.choice(["old", "old", "young", "family", "family", "disabled", "student"])
            grown = 2 if rng.random() < (0.2 if kind == "student" else 0.45) else 1
            kids = rng.randint(1, 4) if kind == "family" else (rng.randint(0, 2) if rng.random() < 0.25 else 0)
            adults, children = [], []
            for a in range(grown):
                age = dict(old=(65, 92), young=(19, 40), family=(21, 55), disabled=(20, 66), student=(18, 24))[kind]
                name = f"p{key}_{a}"
                wages = rng.choice([0, 0, rng.randint(500, 9_000), rng.randint(9_000, 45_000), rng.randint(45_000, 110_000)]) if kind != "old" else rng.choice([0, 0, 0, rng.randint(500, 60_000)])
                ill = kind == "disabled" or rng.random() < 0.08
                s["people"][name] = {
                    "age": y(rng.randint(*age)), "employment_income": y(wages),
                    "social_security_retirement": y(rng.randint(2_000, 30_000) if kind == "old" and rng.random() < 0.85 else 0),
                    "social_security_disability": y(rng.randint(2_000, 22_000) if ill and kind != "old" and rng.random() < 0.4 else 0),
                    "is_disabled": y(ill), "is_blind": y(rng.random() < 0.05), "is_permanently_and_totally_disabled": y(ill and rng.random() < 0.6),
                    "bank_account_assets": y(rng.choice([0, 100, 900, 1_900, 2_500, 8_000, 60_000, 200_000])),
                    "is_full_time_college_student": y(kind == "student"), "medicare_part_d_enrolled": y(kind == "old" or rng.random() < 0.1),
                    "taxable_interest_income": y(rng.choice([0, 0, 0, 40, 900])),
                }
                adults.append(name)
            for c in range(kids):
                name = f"c{key}_{c}"
                s["people"][name] = {"age": y(rng.randint(0, 17)), "is_disabled": y(rng.random() < 0.15), "employment_income": y(0)}
                children.append(name)
            unit = adults + children
            s["tax_units"][f"t{key}"] = {"members": unit}
            s["families"][f"f{key}"] = {"members": unit}
            s["marital_units"][f"m{key}"] = {"members": adults}
            for c in children:
                s["marital_units"][f"m{c}"] = {"members": [c]}
            s["spm_units"][f"s{key}"] = {
                "members": unit, "gas_expense": y(rng.randint(0, 1_800)), "pre_subsidy_electricity_expense": y(rng.randint(100, 2_800)),
                "heating_type": y(rng.choice(["NATURAL_GAS", "ELECTRICITY", "FUEL_OIL", "PROPANE"])), "phone_cost": y(rng.randint(0, 900)),
                "broadband_cost": y(rng.randint(0, 900)),
            }
            home += unit
        s["households"][f"h{h}"] = {"members": home, "state_code": y(state), "is_on_tribal_land": y(rng.random() < 0.2)}
    return s


FLAGS = ["receives_ssi", "receives_wic", "receives_snap", "receives_tanf"]


def months_of(count, seed, share=0.35):
    """A table of units by months. A unit that ever has the flag has a random set of months."""
    import numpy as np

    rng = np.random.default_rng(seed)
    table = np.zeros((count, 12), dtype=bool)
    for i in np.flatnonzero(rng.random(count) < share):
        shape = rng.integers(0, 6)
        if shape == 0:
            table[i] = True
        elif shape == 1:
            table[i, 11] = True
        elif shape == 2:
            table[i, :11] = True
        elif shape == 3:
            table[i, rng.integers(0, 12)] = True
        else:
            table[i] = rng.random(12) < 0.4
    return table


def set_flags(simulation, year, mode, seed):
    """none: nothing. annual: one yearly answer, as survey data gives. vary: months differ.
    any, june, january, december: every month equal to that reading of the vary table."""
    import numpy as np

    if mode == "none":
        return
    for index, name in enumerate(FLAGS):
        entity = simulation.tax_benefit_system.get_variable(name).entity.key
        table = months_of(simulation.populations[entity].count, seed + index)
        column = dict(annual=table.any(axis=1), any=table.any(axis=1), june=table[:, 5], january=table[:, 0], december=table[:, 11]).get(mode)
        if mode == "annual":
            simulation.set_input(name, str(year), column)
            continue
        for month in range(12):
            simulation.set_input(name, f"{year}-{month + 1:02d}", table[:, month] if column is None else column)
