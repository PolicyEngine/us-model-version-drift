"""Compare two local API checkouts with their installed country models."""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import subprocess
import sys
from dataclasses import asdict
from datetime import date
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

PINS = {
    "policyengine": "6.25.3",
    "policyengine-us": "2.2.5",
    "policyengine-uk": "3.0.1",
    "policyengine-core": "3.43.0",
}
SEED = 20261227

# A county in every state and DC for the bundle's county SPM selection.
COUNTIES = dict(
    entry.split("-")
    for entry in """
    AL-01073 AK-02020 AZ-04013 AR-05119 CA-06037 CO-08031 CT-09003 DE-10003
    DC-11001 FL-12086 GA-13121 HI-15003 ID-16001 IL-17031 IN-18097 IA-19153
    KS-20091 KY-21111 LA-22071 ME-23005 MD-24031 MA-25025 MI-26163 MN-27053
    MS-28049 MO-29095 MT-30111 NE-31055 NV-32003 NH-33011 NJ-34013 NM-35001
    NY-36061 NC-37183 ND-38017 OH-39049 OK-40109 OR-41051 PA-42101 RI-44007
    SC-45019 SD-46099 TN-47157 TX-48201 UT-49035 VT-50007 VA-51059 WA-53033
    WV-54039 WI-55079 WY-56021
    """.split()
)


def person(year, age, **inputs):
    return {"age": {year: age}, **{key: {year: value} for key, value in inputs.items()}}


def us_home(year, state, adult, partner=None, children=(), *, suffix=""):
    people = {"you" + suffix: adult}
    if partner:
        people["partner" + suffix] = partner
    marital_units = {"adults" + suffix: {"members": list(people)}}
    for index, age in enumerate(children, 1):
        name = f"child {index}{suffix}"
        people[name] = person(year, age, is_tax_unit_dependent=True)
        marital_units[name] = {"members": [name]}
    groups = {
        plural: {"family" + suffix: {"members": list(people)}}
        for plural in ("families", "tax_units", "spm_units")
    }
    return {
        "people": people,
        **groups,
        "marital_units": marital_units,
        "households": {
            "home" + suffix: {
                "members": list(people),
                "state_name": {year: state},
                "county_fips": {year: COUNTIES[state]},
            }
        },
    }


def state_homes(year):
    # One adult of each age 18 to 90, pairing ages 47 and up. Children 1 to 17.
    for index, state in enumerate(COUNTIES):
        age = 18 + index + max(0, index - 29)
        partner = None
        if age >= 47:
            partner = (
                person(year, age + 1, social_security_retirement=18_000)
                if age >= 65
                else person(year, age + 1, employment_income=21_000)
            )
        if age >= 65:
            adult = person(year, age, social_security_retirement=24_000)
        elif age == 36:
            adult = person(
                year, age, is_disabled=True, social_security_disability=15_000
            )
        elif age == 27:
            adult = person(year, age)
        else:
            adult = person(year, age, employment_income=12_000 + (index % 9) * 9_000)
        children = (age - 29,) if 30 <= age <= 46 else ()
        home = us_home(year, state, adult, partner, children)
        if age == 27:
            home["spm_units"]["family"]["snap"] = {year: 2_400}
        yield "us", state, home


def uk_home(year, region, age, pay, rent, *, couple=False, children=()):
    people = {
        "you": (
            person(year, age, state_pension_reported=11_500)
            if age >= 68
            else person(year, age, employment_income=pay)
        )
    }
    if couple:
        people["partner"] = person(year, age + 1, employment_income=16_000)
    for index, child_age in enumerate(children, 1):
        people[f"child {index}"] = person(year, child_age)
    return {
        "people": people,
        "benunits": {"family": {"members": list(people)}},
        "households": {
            "home": {
                "members": list(people),
                "region": {year: region},
                "tenure_type": {year: "RENT_PRIVATELY" if rent else "OWNED_OUTRIGHT"},
                "rent": {year: rent},
            }
        },
    }


def axis(year, name, maximum, count=3):
    return [{"name": name, "period": year, "min": 0, "max": maximum, "count": count}]


def homes(year):
    yield from state_homes(year)
    shared = us_home(year, "NY", person(year, 28, employment_income=38_000))
    shared["people"]["roommate"] = person(year, 30, employment_income=49_000)
    shared["households"]["home"]["members"].append("roommate")
    for plural in ("families", "tax_units", "spm_units", "marital_units"):
        shared[plural]["roommate"] = {"members": ["roommate"]}
    yield "us", "two tax units", shared

    for region in ("LONDON", "SCOTLAND", "WALES", "NORTHERN_IRELAND", "SOUTH_EAST"):
        yield "uk", f"{region} single", uk_home(year, region, 27, 32_000, 12_000)
        yield "uk", f"{region} couple", uk_home(
            year, region, 39, 25_000, 9_000, couple=True, children=(3, 8)
        )
        yield "uk", f"{region} pensioner", uk_home(year, region, 75, 0, 0)

    for country in ("ca", "ng", "il"):
        for age in (25, 44, 72):
            yield country, f"age {age}", {
                "people": {"you": person(year, age)},
                "households": {"home": {"members": ["you"]}},
            }

    for state, age, name, amount, period in (
        ("TX", 40, "employment_income", 30_000, "2024"),
        ("NJ", 45, "social_security_disability", 18_000, "2024"),
        ("CA", 38, "self_employment_income", 30_000, "2024"),
        ("FL", 70, "social_security_retirement", 20_000, "2024"),
        ("MD", 33, "employment_income", 3_000, f"{year}-01"),
    ):
        adult = {**person(year, age), name: {period: amount}}
        yield "us", f"{state} {name} {period}", us_home(
            year, state, adult, children=(4,) if state == "MD" else ()
        )

    wages = axis(year, "employment_income", 80_000, count=5)
    yield "us", "wages", {
        **us_home(year, "TX", person(year, 35, employment_income=30_000), children=(5,)),
        "axes": [wages],
    }
    yield "us", "two groups", {
        **us_home(year, "OH", person(year, 40)),
        "axes": [wages, axis(year, "self_employment_income", 20_000)],
    }
    yield "us", "blank pay input", {
        **us_home(year, "CA", person(year, 41)),
        "axes": [axis(year, "employment_income_before_lsr", 60_000)],
    }
    yield "uk", "pay", {
        **uk_home(year, "WALES", 35, 21_000, 8_000),
        "axes": [axis(year, "employment_income", 60_000, count=4)],
    }

    first = us_home(
        year, "MN", person(year, 35, employment_income=30_000), children=(3,)
    )
    second = us_home(
        year,
        "MN",
        person(year, 37, employment_income=30_000),
        children=(4,),
        suffix=" next door",
    )
    yield "us", "Minnesota fees", {key: first[key] | second[key] for key in first}
    yield from zero_homes(year)


def zero_homes(year):
    """Entered zeros, and UK pay entered for 2024 only. Added to the script's own homes."""
    zeros = person(
        year, 40, employment_income=0, self_employment_income=0,
        social_security_disability=0, unemployment_compensation=0, is_disabled=False,
    )
    home = us_home(year, "TX", zeros, children=(6,))
    home["spm_units"]["family"]["snap"] = {year: 0}
    yield "us", "added: zeros TX", home
    for state, age, name, amount in (
        ("FL", 41, "employment_income", 30_000),
        ("NY", 42, "employment_income_before_lsr", 30_000),
        ("NJ", 45, "social_security_disability", 18_000),
    ):
        adult = {**person(year, age), name: {"2024": amount, year: 0}}
        yield "us", f"added: {name} 2024 and zero now {state}", us_home(year, state, adult)
    home = uk_home(year, "LONDON", 30, 0, 0)
    home["people"]["you"]["savings_interest_income"] = {year: 0}
    home["households"]["home"]["council_tax"] = {year: 0}
    yield "uk", "added: zeros", home
    for label, pay in (
        ("added: employment_income 2024", {"2024": 25_000}),
        ("added: employment_income 2024 and zero now", {"2024": 25_000, year: 0}),
    ):
        home = uk_home(year, "WALES", 38, 0, 6_000)
        home["people"]["you"]["employment_income"] = pay
        yield "uk", label, home


def add_fees(home, metadata, year):
    """Enter January's registration fee only for the first family."""
    if "weekly_hours_worked" in metadata["variables"]:
        for parent in ("you", "you next door"):
            home["people"][parent]["weekly_hours_worked"] = {year: 35}
    name = "mn_ccap_registration_fee"
    entity = metadata["variables"][name]["entity"]
    plural = metadata["entities"][entity]["plural"]
    recipient = "child 1" if plural == "people" else next(iter(home[plural]))
    home[plural][recipient][name] = {f"{year}-01": 85}


def json_default(value):
    if isinstance(value, date):
        return value.isoformat()
    raise TypeError(f"Unexpected response type {type(value).__name__}")


def wanted(only, year, code):
    """us-2026 is one part, uk-2026 another; rest is everything that isn't a US home."""
    return only == "all" or (code != "us" if only == "rest" else only == f"{code}-{year}")


def run_worker(root, output, only):
    """Import just this checkout and time the service call for each home."""
    sys.path.insert(0, str(root))
    installed = {name: version(name) for name in PINS}
    if installed != PINS:
        raise RuntimeError(f"Expected {PINS}, found {installed}")

    import numpy as np

    random.seed(SEED)
    np.random.seed(SEED)
    from policyengine_api import country
    from policyengine_api.services import household_calculation_service as service

    for module in (country, service):
        if not Path(module.__file__).resolve().is_relative_to(root):
            raise RuntimeError(f"Wrong API checkout for {module.__file__}")

    calculator = service.HouseholdCalculationService(
        country_provider=lambda: country.COUNTRIES,
        cache=object(),  # Inline calculations must never read or write the cache.
    )
    options = service.HouseholdCalculationOptions(add_missing=True)
    with output.open("w", encoding="utf-8") as stream:
        for year in ("2026", "2027"):
            for index, (code, label, home) in enumerate(homes(year)):
                if not wanted(only, year, code):
                    continue
                case = {"year": year, "country": code, "home": label}
                print(case, file=sys.stderr, flush=True)
                row = {"case": case, "seconds": None}
                random.seed(SEED + index)
                np.random.seed(SEED + index)
                if code in ("ca", "ng", "il") and code not in country.COUNTRIES:
                    row["unsupported"] = True
                else:
                    try:
                        if label == "Minnesota fees":
                            add_fees(home, country.COUNTRIES[code].metadata, year)
                        start = perf_counter()
                        try:
                            answer = calculator.calculate_household(
                                code, home, {}, options=options
                            )
                        finally:
                            row["seconds"] = perf_counter() - start
                        row["answer"] = asdict(answer)
                    except Exception as exc:
                        row["error"] = f"{type(exc).__name__}: {exc}"
                        if hasattr(exc, "invalid_inputs"):
                            row["issues"] = [
                                error.to_dict() for error in exc.invalid_inputs
                            ]
                # Internal transport preserves non-finite floats as floats.
                print(json.dumps(row, default=json_default), file=stream, flush=True)


MISSING = object()


def describe(value):
    if value is MISSING:
        return {"type": "absent"}
    if isinstance(value, float) and not math.isfinite(value):
        return {"type": "float", "value": str(value)}
    if isinstance(value, (list, dict)):
        return {"type": type(value).__name__, "length": len(value)}
    return {"type": type(value).__name__, "value": value}


def differences(before, after, path=()):
    """Descend into every object and every point, distinguishing true, 1 and 1.0."""
    if before is MISSING or after is MISSING:
        value = after if before is MISSING else before
        if isinstance(value, dict) and value:
            for key in sorted(value):
                yield from differences(
                    MISSING if before is MISSING else before[key],
                    MISSING if after is MISSING else after[key],
                    (*path, key),
                )
            return
        kind = "extra" if before is MISSING else "missing"
    elif type(before) is not type(after):
        kind = "type"
    elif isinstance(before, dict):
        for key in sorted(before.keys() | after.keys()):
            yield from differences(
                before.get(key, MISSING), after.get(key, MISSING), (*path, key)
            )
        return
    elif isinstance(before, list):
        if len(before) != len(after):
            yield "list_length", path, len(before), len(after)
        for index in range(max(len(before), len(after))):
            yield from differences(
                before[index] if index < len(before) else MISSING,
                after[index] if index < len(after) else MISSING,
                (*path, index),
            )
        return
    elif before == after or (
        isinstance(before, float) and math.isnan(before) and math.isnan(after)
    ):
        return
    else:
        kind = "value"
    yield kind, path, before, after


def compare(before, after):
    """Emit JSON Lines, with an explicit status even when both sides failed."""
    case = before.pop("case")
    if case != after.pop("case"):
        raise RuntimeError(f"Different case order at {case}")
    summary = {
        **case,
        "before_seconds": before.pop("seconds"),
        "after_seconds": after.pop("seconds"),
    }
    if "error" in before or "error" in after:
        status = "error"
    elif "unsupported" in before and "unsupported" in after:
        status = "unsupported"
    elif "unsupported" in before or "unsupported" in after:
        status = "error"
    else:
        status = "compared"

    count = 0
    for kind, path, left, right in differences(before, after):
        row = {
            **case,
            "kind": kind,
            "path": path,
            "before": describe(left),
            "after": describe(right),
        }
        print(json.dumps(row, allow_nan=False))
        count += 1
    for side, row in (("before", before), ("after", after)):
        if "error" in row:
            summary[side + "_error"] = row["error"]
            summary[side + "_issues"] = row.get("issues", [])
    summary.update(kind="summary", status=status, differences=count)
    print(json.dumps(summary, allow_nan=False), flush=True)
    return status == "error"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--only", default="all")
    parser.add_argument("--keep", type=Path, required=True)
    args = parser.parse_args()
    failed = False
    args.keep.mkdir(parents=True, exist_ok=True)
    before, after = args.keep / "before.jsonl", args.keep / "after.jsonl"
    # Side by side, so that both meet the same load and one part takes half the time.
    running = []
    for root, output in ((args.before.resolve(), before), (args.after.resolve(), after)):
        python = root / ".venv/bin/python"
        running.append(
            subprocess.Popen(
                [
                    str(python) if python.is_file() else sys.executable,
                    str(Path(__file__).resolve()),
                    "--worker",
                    str(root),
                    str(output.resolve()),
                    args.only,
                ],
                cwd=root,
                env={**os.environ, "PYTHONHASHSEED": str(SEED), "PYTHONPATH": ""},
                stdout=sys.stderr,
            )
        )
    if any([process.wait() for process in running]):
        raise RuntimeError("A worker stopped")
    with before.open(encoding="utf-8") as old, after.open(encoding="utf-8") as new:
        for left, right in zip(old, new, strict=True):
            failed |= compare(json.loads(left), json.loads(right))
    return int(failed)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        run_worker(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4])
    else:
        raise SystemExit(main())
