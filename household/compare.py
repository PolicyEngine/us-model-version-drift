"""Compare two local API checkouts with their installed country models."""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import subprocess
import sys
from dataclasses import asdict, replace
from datetime import date, datetime, timezone
from email.utils import format_datetime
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


CTC = {"gov.irs.credits.ctc.amount.base[0].amount": {"2026-01-01.2100-12-31": 3_600}}
STANDARD = {"gov.irs.deductions.standard.amount.JOINT": {"2026-01-01.2100-12-31": 40_000}}
YOUNG_CHILD = {"gov.states.ca.tax.income.credits.young_child.amount": {"2026-01-01.2100-12-31": 2_000}}
RESPONSES = {
    "gov.simulation.labor_supply_responses.elasticities.substitution.all": {"2026-01-01.2100-12-31": 0.25},
    "gov.simulation.labor_supply_responses.elasticities.income": {"2026-01-01.2100-12-31": -0.05},
    "gov.irs.income.bracket.rates.1": {"2026-01-01.2100-12-31": 0.12},
}
EMPLOYER = {"gov.contrib.crfb.tax_employer_payroll_tax.in_effect": {"2026-01-01.2100-12-31": True}}
ALLOWANCE = {"gov.hmrc.income_tax.allowances.personal_allowance.amount": {"2026-01-01.2100-12-31": 15_000}}


def without_county(home):
    del home["households"]["home"]["county_fips"]
    return home


def two_units(year, state="NY"):
    shared = us_home(year, state, person(year, 28, employment_income=38_000))
    shared["people"]["roommate"] = person(year, 30, employment_income=49_000)
    shared["households"]["home"]["members"].append("roommate")
    for plural in ("families", "tax_units", "spm_units", "marital_units"):
        shared[plural]["roommate"] = {"members": ["roommate"]}
    return shared


def new_homes(year):
    """Homes added for the final commits: country, label, home and what the request says besides the home."""
    def pay(age, amount, **more):
        return person(year, age, employment_income=amount, **more)

    wages = axis(year, "employment_income", 80_000, count=5)
    # Ordinary reforms.
    yield "us", "reform: child tax credit", us_home(year, "TX", pay(34, 32_000), children=(4, 9)), {"policy": CTC}
    yield "us", "reform: standard deduction, chart", {
        **us_home(year, "GA", pay(38, 40_000), pay(37, 15_000), children=(7,)), "axes": [wages]}, {"policy": STANDARD}
    yield "us", "reform: California young child credit", us_home(year, "CA", pay(29, 24_000), children=(3,)), {"policy": YOUNG_CHILD}
    late = us_home(year, "NY", {**person(year, 36), "employment_income": {"2024": 30_000}}, children=(8,))
    yield "us", "reform: child tax credit, pay for 2024 only", late, {"policy": CTC}
    yield "uk", "reform: personal allowance", uk_home(year, "WALES", 39, 25_000, 9_000, couple=True, children=(3, 8)), {"policy": ALLOWANCE}
    # A chosen SPM measurement.
    yield "us", "SPM county", us_home(year, "WA", pay(41, 45_000), pay(40, 12_000), children=(6,)), {"spm": {"geography_kind": "county"}}
    yield "us", "SPM county, chart", {**us_home(year, "IL", pay(33, 30_000), children=(2,)), "axes": [wages]}, {"spm": {"geography_kind": "county"}}
    yield "us", "SPM national", us_home(year, "AZ", pay(31, 28_000), children=(5,)), {"spm": {"geography_kind": "national"}}
    yield "us", "SPM national, two tax units", two_units(year), {"spm": {"geography_kind": "national"}}
    yield "us", "SPM county, no county entered (a refusal today)", without_county(us_home(year, "PA", pay(44, 36_000))), {"spm": {"geography_kind": "county"}}
    # No county.
    for state, home in (
        ("CA", us_home(year, "CA", pay(26, 27_000))),
        ("TX", us_home(year, "TX", pay(35, 41_000), pay(34, 18_000), children=(2, 11))),
        ("NY", us_home(year, "NY", pay(30, 22_000), children=(1,))),
        ("FL", us_home(year, "FL", person(year, 71, social_security_retirement=19_000), person(year, 69, social_security_retirement=11_000))),
        ("MN", us_home(year, "MN", pay(42, 52_000), children=(10, 15))),
        ("OH", us_home(year, "OH", person(year, 58, is_disabled=True, social_security_disability=14_400))),
        ("CO", us_home(year, "CO", person(year, 48))),
        ("MA", us_home(year, "MA", pay(63, 64_000), pay(61, 30_000))),
    ):
        yield "us", f"no county {state}", without_county(home), {}
    # Charts.
    yield "us", "chart 2 x 3", {
        **us_home(year, "OH", pay(40, 20_000), pay(39, 25_000), children=(6,)),
        "axes": [axis(year, "employment_income", 50_000, count=2), axis(year, "self_employment_income", 20_000, count=3)]}, {}
    yield "uk", "chart 2 x 3", {
        **uk_home(year, "SCOTLAND", 39, 25_000, 9_000, couple=True, children=(5,)),
        "axes": [axis(year, "employment_income", 50_000, count=2), axis(year, "savings_interest_income", 6_000, count=3)]}, {}
    yield "us", "chart self-employment", {
        **us_home(year, "NC", person(year, 45), pay(43, 26_000)), "axes": [axis(year, "self_employment_income", 60_000, count=4)]}, {}
    yield "us", "chart hours", {
        **us_home(year, "MI", pay(29, 14_000), children=(4,)), "axes": [axis(year, "weekly_hours_worked", 40, count=5)]}, {}
    yield "us", "chart long-term gains", {
        **us_home(year, "VA", pay(52, 48_000), pay(50, 20_000)), "axes": [axis(year, "long_term_capital_gains", 30_000, count=4)]}, {}
    yield "us", "chart long-term gains, pay for 2024 only", {
        **us_home(year, "TX", {**person(year, 47), "employment_income": {"2024": 30_000}}), "axes": [axis(year, "long_term_capital_gains", 30_000, count=3)]}, {}
    # The four inputs that the US model moves, entered together for two adults.
    yield "us", "pay, self-employment, hours and gains", us_home(
        year, "CO", pay(44, 40_000, weekly_hours_worked=38, long_term_capital_gains=2_000),
        person(year, 42, self_employment_income=21_000, weekly_hours_worked=25), children=(6, 13)), {}


def stored_homes(year):
    """Saved homes: calculated once through the stored route, then read once from the cache."""
    wages = axis(year, "employment_income", 80_000, count=4)
    yield "us", "stored: pay", us_home(year, "OH", person(year, 33, employment_income=34_000)), {}
    yield "us", "stored: pay for 2024 only", us_home(year, "MD", {**person(year, 40), "employment_income": {"2024": 30_000}}, children=(7,)), {}
    yield "us", "stored: chart", {**us_home(year, "TX", person(year, 35, employment_income=30_000), children=(5,)), "axes": [wages]}, {}
    yield "us", "stored: saved national SPM", us_home(year, "AZ", person(year, 31, employment_income=28_000)), {"spm": {"geography_kind": "national"}}
    yield "uk", "stored: couple", uk_home(year, "SCOTLAND", 39, 25_000, 9_000, couple=True, children=(3, 8)), {}
    yield "uk", "stored: chart", {**uk_home(year, "WALES", 35, 21_000, 8_000), "axes": [axis(year, "employment_income", 60_000, count=3)]}, {}


STAGING = "both: us-single-reform-added-variables (staging test)"


def both_homes(year):
    """Homes that go through the API and through the simulation service."""
    def pay(age, amount, **more):
        return person(year, age, employment_income=amount, **more)

    # The home of the API's own staging test, case us-single-reform-added-variables, with a run amount of 0.
    yield "us", STAGING, {
        "people": {"you": {"age": {year: 29}, "employment_income": {year: 61_000}}},
        **{f"{plural}": {f"{one}-1": {"members": ["you"], **({"state_name": {year: "NY"}} if one == "household" else {})}} for one, plural in (
            ("household", "households"), ("family", "families"), ("tax_unit", "tax_units"), ("spm_unit", "spm_units"), ("marital_unit", "marital_units"))},
    }, {"policy": {"gov.irs.deductions.standard.amount.SINGLE": {f"{year}-01-01.2100-12-31": 20_000}}}
    yield "us", "both: pay TX", us_home(year, "TX", pay(30, 30_000)), {}
    yield "us", "both: pay, self-employment, hours and gains", us_home(
        year, "CA", pay(44, 40_000, weekly_hours_worked=38, long_term_capital_gains=2_000),
        person(year, 42, self_employment_income=21_000, weekly_hours_worked=25), children=(6,)), {}
    yield "us", "both: pensioners FL", us_home(year, "FL", person(year, 70, social_security_retirement=24_000), person(year, 71, social_security_retirement=18_000)), {}
    yield "us", "both: two tax units NY", two_units(year), {}
    yield "us", "both: disability OH", us_home(year, "OH", person(year, 36, is_disabled=True, social_security_disability=15_000), children=(7,)), {}
    yield "us", "both: pay for 2024 only", us_home(year, "TX", {**person(year, 40), "employment_income": {"2024": 30_000}}), {}
    yield "us", "both: child tax credit reform", us_home(year, "NC", pay(34, 32_000), children=(4, 9)), {"policy": CTC}
    yield "us", "both: national SPM", us_home(year, "AZ", pay(31, 28_000), children=(5,)), {"spm": {"geography_kind": "national"}}
    yield "us", "both: chart", {**us_home(year, "TX", pay(35, 30_000), children=(5,)), "axes": [axis(year, "employment_income", 80_000, count=5)]}, {}
    yield "uk", "both: pay London", uk_home(year, "LONDON", 27, 32_000, 12_000), {}
    yield "uk", "both: couple Scotland", uk_home(year, "SCOTLAND", 39, 25_000, 9_000, couple=True, children=(3, 8)), {}
    yield "uk", "both: chart", {**uk_home(year, "WALES", 35, 21_000, 8_000), "axes": [axis(year, "employment_income", 60_000, count=4)]}, {}


def extra_homes(year):
    """Homes added after the first run: what the marginal tax rates in the first run called for."""
    def pay(age, amount, **more):
        return person(year, age, employment_income=amount, **more)

    yield "us", "extra: Social Security and pay NJ", us_home(year, "NJ", pay(67, 25_000, social_security_retirement=18_000), pay(64, 15_000)), {}
    yield "us", "extra: chart of pay, one child NY", {
        **us_home(year, "NY", pay(34, 30_000), children=(5,)), "axes": [axis(year, "employment_income", 60_000, count=5)]}, {}
    # As the website sends it: the varied person's pay is null beside the axis.
    couple = us_home(year, "PA", {**person(year, 38), "employment_income": {year: None}}, pay(36, 18_000), children=(7,))
    yield "us", "extra: website chart, couple with a child PA", {**couple, "axes": [axis(year, "employment_income", 60_000, count=5)]}, {}
    yield "us", "extra: long-term gains and pay, no child VA", us_home(year, "VA", pay(50, 60_000, long_term_capital_gains=10_000)), {}
    # A reform with labour supply responses: there the marginal tax rate decides the pay, so a wrong rate would move results.
    yield "us", "extra: reform with labour supply responses, two children TX", us_home(year, "TX", pay(34, 32_000), children=(4, 9)), {"policy": RESPONSES}
    # The revenue variables that calculate a second time without one income: two of them are zero without this reform.
    yield "us", "extra: reform that taxes employer payroll taxes, Social Security and pay NJ", us_home(
        year, "NJ", pay(67, 45_000, social_security_retirement=18_000), pay(64, 25_000)), {"policy": EMPLOYER}
    # The first family of "Minnesota fees" alone: what one January fee of $85 gives when nobody else's blank stands beside it.
    alone = us_home(year, "MN", pay(35, 30_000, weekly_hours_worked=35), children=(3,))
    alone["spm_units"]["family"]["mn_ccap_registration_fee"] = {f"{year}-01": 85}
    yield "us", "extra: Minnesota fee for January, one family", alone, {}
    # The same reform in a state whose marginal rate moved: here the pay response and net income follow the rate.
    yield "us", "extra: reform with labour supply responses, one child IN", us_home(year, "IN", pay(34, 32_000), children=(5,)), {"policy": RESPONSES}


# Homes that also go through the route /calculate, which never fills blanks: marginal tax rate and net income only.
PROBE = {"SPM national", "MI", "MS", "MN", "extra: Social Security and pay NJ", "extra: chart of pay, one child NY", "extra: long-term gains and pay, no child VA"}


def cases(only, metadata=None):
    """The homes of one part, each with a seed of its own.

    us-2026-a1 to a3, us-2026-b1 to b3 and the same for 2027: every sixth US home of the first comparison (a: the even places, b: the odd ones). rest: all its other homes. new-2026-us1 to 3, new-2027-us1 to 3,
    new-uk: the homes added for the final commits. stored-2026, extra-2026, both-2026-1, both-2026-2 and the same for 2027, as named above.
    """
    group, _, tail = only.partition("-")
    for year in ("2026", "2027"):
        if group in ("us", "rest"):
            found = [(code, label, home, {}, index) for index, (code, label, home) in enumerate(homes(year))]
            if group == "rest":
                found = [row for row in found if row[0] != "us"]
            else:
                found = [row for row in found if row[0] == "us"]
                wanted_year, _, half = tail.partition("-")
                found = [row for i, row in enumerate(found) if year == wanted_year and i % 6 == "ab".index(half[0]) + 2 * (int(half[1]) - 1)]
        else:
            source = {"new": new_homes, "stored": stored_homes, "both": both_homes, "extra": extra_homes}[group]
            found = [(*row, (2_000 if group == "extra" else 1_000) + index) for index, row in enumerate(source(year))]
            if group == "new":
                found = [row for row in found if (row[0] == "uk" if tail == "uk" else row[0] == "us" and tail[:-1] == f"{year}-us" and row[4] % 3 == int(tail[-1]) - 1)]
            elif group in ("stored", "extra", "both"):
                wanted_year, _, half = tail.partition("-")
                found = [row for i, row in enumerate(found) if year == wanted_year and (not half or i % 2 == int(half) - 1)]
        for code, label, home, extra, index in found:
            if label == "Minnesota fees" and metadata is not None:
                add_fees(home, metadata(code), year)
            yield {"year": year, "country": code, "home": label}, home, extra, SEED + index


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


def label_of(case):
    return case["home"]


def json_default(value):
    if isinstance(value, date):
        # The text that the API's Flask encoder writes, for a date or a time.
        moment = value if isinstance(value, datetime) else datetime(value.year, value.month, value.day)
        return format_datetime(moment.replace(tzinfo=timezone.utc), usegmt=True)
    raise TypeError(f"Unexpected response type {type(value).__name__}")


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
    stored = StoredRoute(service, country) if only.startswith("stored") else None
    with output.open("w", encoding="utf-8") as stream:
        for case, home, extra, seed in cases(only, lambda code: country.COUNTRIES[code].metadata):
            code = case["country"]
            print(case, file=sys.stderr, flush=True)
            row = {"case": case, "seconds": None}
            random.seed(seed)
            np.random.seed(seed)
            if code in ("ca", "ng", "il") and code not in country.COUNTRIES:
                row["unsupported"] = True
            else:
                try:
                    options = service.HouseholdCalculationOptions(
                        add_missing=True, spm=extra.get("spm"), spm_requested="spm" in extra
                    )
                    policy = extra.get("policy", {})
                    start = perf_counter()
                    try:
                        if stored is None:
                            answer = calculator.calculate_household(code, home, policy, options=options)
                        else:
                            answer = stored.calculate(code, home, policy, extra)
                    finally:
                        row["seconds"] = perf_counter() - start
                    row["answer"] = asdict(answer)
                    if stored is not None:
                        row["stored"] = stored.check(code, home, policy, extra, row["answer"], calculator, options)
                    if label_of(case) in PROBE:
                        asks = json.loads(json.dumps(home))
                        for one in asks["people"].values():
                            one["marginal_tax_rate"] = {case["year"]: None}
                        next(iter(asks["households"].values()))["household_net_income"] = {case["year"]: None}
                        small = calculator.calculate_household(code, asks, policy, options=replace(options, add_missing=False)).household
                        row["calculate_route"] = {
                            "marginal_tax_rate": {name: one["marginal_tax_rate"][case["year"]] for name, one in small["people"].items()},
                            "household_net_income": next(iter(small["households"].values()))["household_net_income"][case["year"]]}
                except Exception as exc:
                    row["error"] = f"{type(exc).__name__}: {exc}"
                    if hasattr(exc, "invalid_inputs"):
                        row["issues"] = [error.to_dict() for error in exc.invalid_inputs]
            # Internal transport preserves non-finite floats as floats.
            print(json.dumps(row, default=json_default), file=stream, flush=True)


class StoredRoute:
    """calculate_stored_household with a saved home handed over in memory and the repository's in-memory cache."""

    def __init__(self, service, country):
        from policyengine_api.data.v1_models import Household, Policy
        from policyengine_api.runtime_cache.core import CacheNamespace
        from policyengine_api.runtime_cache.fake import InMemoryCacheBackend
        from policyengine_api.runtime_cache.household_calculations import HouseholdCalculationCache

        self.household, self.policy, self.saved, self.number = Household, Policy, {}, 0
        self.backend = InMemoryCacheBackend()
        self.service = service.HouseholdCalculationService(
            primary_session_factory=lambda: self,
            cache=HouseholdCalculationCache(self.backend, CacheNamespace("test", "api")),
            country_provider=lambda: country.COUNTRIES,
        )

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def scalar(self, statement):
        return self.saved[statement.column_descriptions[0]["entity"]]

    def calculate(self, code, home, policy, extra):
        self.number += 1
        home = json.loads(json.dumps({**home, **({"spm": extra["spm"]} if "spm" in extra else {})}))
        self.saved = {
            self.household: self.household(id=self.number, country_id=code, label=None, api_version="", household_json=home, household_hash=f"home-{self.number}"),
            self.policy: self.policy(id=1, country_id=code, label=None, api_version="", policy_json=policy, policy_hash="policy"),
        }
        return self.service.calculate_stored_household(code, self.number, 1)

    def check(self, code, home, policy, extra, first, calculator, options):
        """Read the same home again, and calculate it once more as the request route does."""
        start = perf_counter()
        second = asdict(self.service.calculate_stored_household(code, self.number, 1))
        seconds = perf_counter() - start
        plain = json.loads(json.dumps(first, default=json_default))
        read = json.loads(json.dumps(second, default=json_default))
        direct = json.loads(json.dumps(asdict(calculator.calculate_household(code, home, policy, options=options)), default=json_default))
        flags = [first.pop("cached"), second.pop("cached")]
        for one in (plain, read, direct):
            one.pop("cached")
        first["cached"] = flags[0]
        return {
            "cached": flags,
            "read_seconds": seconds,
            "keys_in_cache": len(self.backend._values),
            "cells": sum(len(entity) for group in plain["household"].values() if isinstance(group, dict) for entity in group.values()),
            "cached_against_calculated": [describe_row(row) for row in differences(plain, read)][:50],
            "request_route_against_stored": [describe_row(row) for row in differences(direct, plain)][:50],
        }


def describe_row(row):
    kind, path, left, right = row
    return [kind, list(path), describe(left), describe(right)] if kind != "list_length" else [kind, list(path), left, right]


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

    for side, row in (("before", before), ("after", after)):
        if "stored" in row:
            summary[side + "_stored"] = row.pop("stored")
        if "calculate_route" in row:
            summary[side + "_calculate_route"] = row.pop("calculate_route")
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
