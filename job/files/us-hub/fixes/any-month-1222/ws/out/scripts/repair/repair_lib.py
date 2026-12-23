"""Shared pieces for checking the any-month change: a second checkout without the change, and made-up households."""
import json, os, pathlib, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
WS = HERE.parents[2]
REPO = WS / "repo"
CORE = WS.parents[2] / "runtime/core-3.49.37"
OUT = WS / "out/repair"
TMP = pathlib.Path(os.environ.get("TMPDIR", "/tmp"))
BASE = TMP / "main-tree"


def git(*args, cwd=REPO):
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True).stdout


def main_tree():
    """main without the change, as a worktree on this machine."""
    if not BASE.exists():
        git("worktree", "add", "--detach", str(BASE), "HEAD")
    return BASE


def changed():
    names = git("diff", "--name-only", "HEAD").split()
    return sorted(n for n in names if n.startswith("policyengine_us/variables/"))


def child(tree, script, *args, log=None, env=None):
    """Start this script against one tree, in its own process."""
    code = (
        f"import sys, runpy; sys.path[:0] = [{str(CORE)!r}, {str(tree)!r}, {str(HERE)!r}]; "
        f"sys.argv = {[str(script), *map(str, args)]!r}; runpy.run_path({str(script)!r}, run_name='__main__')"
    )
    handle = open(log, "w") if log else None
    return subprocess.Popen([sys.executable, "-I", "-B", "-c", code], cwd=str(tree), stdout=handle, stderr=subprocess.STDOUT if handle else None,
                            env={**os.environ, **(env or {})})


STATES = ["CA", "CT", "DC", "AZ", "HI", "ID", "IL", "IN", "KS", "LA", "NM", "NY", "NC", "VA"]
OTHERS = ["AL", "AK", "AR", "CO", "DE", "FL", "GA", "IA", "KY", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
          "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "WA", "WV", "WI", "WY"]
PERSON_FLAGS = ["receives_ssi", "receives_wic"]
UNIT_FLAGS = ["receives_snap", "receives_tanf"]


def households(number, seed, year, system):
    """Random made-up households as a situation. Every value is annual."""
    import numpy as np

    rng = np.random.default_rng(seed)
    known = set(system.variables)
    people, tax_units, spm_units, families, marital_units, homes = {}, {}, {}, {}, {}, {}

    def value(v):
        return {str(year): v}

    for h in range(number):
        state = str(rng.choice(STATES)) if rng.random() < 0.7 else str(rng.choice(OTHERS))
        split = rng.random() < 0.12  # two units in one home
        members_all = []
        for u in range(2 if split else 1):
            old = rng.random() < 0.45
            adults = 1 + int(rng.random() < 0.45)
            kids = 0 if old and rng.random() < 0.85 else int(rng.integers(0, 4))
            ids = []
            for a in range(adults):
                key = f"h{h}u{u}a{a}"
                age = int(rng.integers(62, 90)) if old else int(rng.integers(19, 64))
                disabled = bool(rng.random() < 0.25)
                working = rng.random() < (0.12 if old else 0.6)
                person = dict(
                    age=age,
                    employment_income=float(np.round(rng.lognormal(9.8, 0.9))) if working else 0.0,
                    social_security_retirement=float(np.round(rng.uniform(3000, 26000))) if old and rng.random() < 0.8 else 0.0,
                    social_security_disability=float(np.round(rng.uniform(3000, 20000))) if disabled and not old and rng.random() < 0.5 else 0.0,
                    is_disabled=disabled,
                    is_blind=bool(rng.random() < 0.04),
                    is_permanently_and_totally_disabled=bool(disabled and rng.random() < 0.5),
                    bank_account_assets=float(np.round(rng.lognormal(7, 1.8))),
                    taxable_interest_income=float(np.round(rng.uniform(0, 400))) if rng.random() < 0.2 else 0.0,
                    is_fully_disabled_service_connected_veteran=bool(rng.random() < 0.03),
                    unemployment_compensation=float(np.round(rng.uniform(500, 6000))) if rng.random() < 0.06 else 0.0,
                    workers_compensation=float(np.round(rng.uniform(500, 6000))) if rng.random() < 0.03 else 0.0,
                    is_full_time_college_student=bool(age < 30 and rng.random() < 0.4),
                    has_medicare_part_d=True,
                )
                people[key] = {k: value(v) for k, v in person.items() if k in known}
                ids.append(key)
            children = []
            for c in range(kids):
                key = f"h{h}u{u}c{c}"
                disabled = bool(rng.random() < 0.12)
                person = dict(age=int(rng.integers(0, 18)), is_disabled=disabled, employment_income=0.0)
                people[key] = {k: value(v) for k, v in person.items()}
                children.append(key)
            unit = f"h{h}u{u}"
            members = ids + children
            tax_units[unit] = {"members": members}
            families[unit] = {"members": members}
            marital_units[unit] = {"members": ids}
            for c in children:
                marital_units[c + "m"] = {"members": [c]}
            spm = dict(
                heat_expense_included_in_rent=bool(rng.random() < 0.2),
                gas_expense=float(np.round(rng.uniform(0, 1500))),
                pre_subsidy_electricity_expense=float(np.round(rng.uniform(200, 2500))),
                heating_type=str(rng.choice(["NATURAL_GAS", "ELECTRICITY", "FUEL_OIL", "PROPANE"])),
                phone_cost=float(np.round(rng.uniform(100, 900))),
                broadband_cost=float(np.round(rng.uniform(100, 900))),
            )
            spm_units[unit] = {"members": members, **{k: value(v) for k, v in spm.items() if k in known}}
            members_all += members
        homes[f"h{h}"] = {"members": members_all, "state_code": value(state), "is_on_tribal_land": value(bool(rng.random() < 0.15))}
    return dict(people=people, tax_units=tax_units, spm_units=spm_units, families=families, marital_units=marital_units, households=homes)


def patterns(count, seed, share):
    """Twelve monthly yes/no columns for each unit. A unit with receipt has every month, one month, a run of months, or December alone."""
    import numpy as np

    rng = np.random.default_rng(seed)
    table = np.zeros((count, 12), dtype=bool)
    for i in np.flatnonzero(rng.random(count) < share):
        kind = rng.integers(0, 5)
        if kind == 0:
            table[i] = True
        elif kind == 1:
            table[i, rng.integers(0, 12)] = True
        elif kind == 2:
            table[i, :11] = True
        elif kind == 3:
            first = rng.integers(0, 12)
            table[i, first : rng.integers(first, 12) + 1] = True
        else:
            table[i, 11] = True
    return table


def set_flags(simulation, year, mode, seed, share=0.16):
    """mode: same (every month equals the first draw's any-month answer), or vary (the months differ)."""
    import numpy as np

    for index, name in enumerate(PERSON_FLAGS + UNIT_FLAGS):
        entity = simulation.tax_benefit_system.get_variable(name).entity.key
        count = simulation.populations[entity].count
        table = patterns(count, seed + 100 + index, share)
        if mode == "same":
            table = np.repeat(table.any(axis=1)[:, None], 12, axis=1)
        for month in range(12):
            simulation.set_input(name, f"{year}-{month + 1:02d}", table[:, month])


def count_spirals():
    """Record every quasi-circular default Core hands out."""
    from policyengine_core.simulations.simulation import Simulation

    seen = {}
    original = Simulation.invalidate_spiral_variables

    def logged(self, variable):
        seen[variable] = seen.get(variable, 0) + 1
        return original(self, variable)

    Simulation.invalidate_spiral_variables = logged
    return seen
