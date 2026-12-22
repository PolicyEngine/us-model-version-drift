"""Made-up households for the before and after comparisons."""

YEAR = 2026


def situation(state, people, tax_units=None, axes=None, year=YEAR, unit_inputs=None):
    names = list(people)
    yr = str(year)
    made = {
        "people": {
            name: {variable: {yr: value} for variable, value in inputs.items()}
            for name, inputs in people.items()
        },
        "households": {"h": {"members": names, "state_code": {yr: state}}},
        "spm_units": {"s": {"members": names}},
        "families": {"f": {"members": names}},
    }
    tax_units = tax_units or [names]
    made["tax_units"] = {
        f"t{i}": {"members": members} for i, members in enumerate(tax_units)
    }
    for variable, value in (unit_inputs or {}).items():
        made["tax_units"]["t0"][variable] = {yr: value}
    if axes:
        made["axes"] = axes
    return made


# A parent of 20 living with her own parent and her baby: the baby and the
# young parent are both children under 21 for the grandparent.
def three_generations(state, earnings=9_000, axes=None, **grandparent):
    return situation(
        state,
        {
            "grandparent": {
                "age": 45,
                "employment_income": earnings,
                **grandparent,
            },
            "parent": {"age": 20, "employment_income": 4_000},
            "child": {"age": 2},
        },
        axes=axes,
    )


def aged_couple(state, **extra):
    return situation(
        state,
        {
            "aged": {
                "age": 70,
                "social_security_retirement": 9_000,
                "employment_income": 6_000,
                **extra,
            },
            "spouse": {"age": 66, "employment_income": 3_000},
        },
    )


def disabled_with_children(state, **extra):
    return situation(
        state,
        {
            "adult": {
                "age": 40,
                "is_disabled": True,
                "is_ssi_disabled": True,
                "social_security_disability": 7_000,
                **extra,
            },
            "partner": {"age": 38, "employment_income": 14_000},
            "child_a": {"age": 9},
            "child_b": {"age": 4, "is_ssi_disabled": True, "is_disabled": True},
        },
    )


def aunt_with_child(state):
    return situation(
        state,
        {
            "aunt": {"age": 50, "employment_income": 2_000},
            "nephew": {"age": 8},
        },
    )


def ny_tuition(year=YEAR):
    return situation(
        "NY",
        {
            "filer": {
                "age": 30,
                "employment_income": 60_000,
                "charitable_cash_donations": 20_000,
            }
        },
        year=year,
        unit_inputs={"ny_allowable_college_tuition_expenses": 10_000},
    )


CASES = {}
for state in ("VA", "NY", "MO", "CO", "IL", "TX"):
    CASES[f"{state} three generations"] = three_generations(state)
    CASES[f"{state} aged couple"] = aged_couple(state)
    CASES[f"{state} disabled adult with children"] = disabled_with_children(state)
    CASES[f"{state} aunt with child"] = aunt_with_child(state)
CASES["NY tuition"] = ny_tuition()
CASES["VA aged worker"] = situation(
    "VA", {"a": {"age": 66, "employment_income": 15_000}}
)
CASES["VA aged worker with child"] = situation(
    "VA",
    {"a": {"age": 66, "employment_income": 21_000}, "b": {"age": 10}},
)
VARIABLES = [
    "household_net_income",
    "medicaid",
    "va_income_tax",
    "ny_income_tax",
    "mo_tanf",
    "co_oap",
    "marginal_tax_rate",
]
