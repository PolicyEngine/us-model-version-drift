"""Independent checks of the New Mexico senior property tax rebate change."""

import importlib.util
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent


def find_repo():
    import policyengine_us

    return pathlib.Path(policyengine_us.__file__).resolve().parents[1]


def child(*args):
    code = (
        "import sys,runpy; sys.path[:0]=%r; sys.argv=%r; runpy.run_path(%r, run_name='__main__')"
        % (sys.path[:2], [__file__, *args], __file__)
    )
    return subprocess.Popen(
        [sys.executable, "-I", "-B", "-c", code],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


def run_yaml(paths, system=None):
    from policyengine_core.tools.test_runner import run_tests

    from policyengine_us import CountryTaxBenefitSystem

    return run_tests(system or CountryTaxBenefitSystem(), paths, {"verbose": False})


def run_pytest(path):
    import pytest

    repo = find_repo()
    return pytest.main(
        ["-q", "-p", "no:cacheprovider", f"--rootdir={repo}", str(repo / path)]
    )


def load(name):
    spec = importlib.util.spec_from_file_location("base_" + name, HERE / f"base_{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, name)


def base_reform():
    from policyengine_core.reforms import Reform

    classes = [
        load(n)
        for n in (
            "nm_property_tax_rebate",
            "nm_property_tax_rebate_eligible",
            "nm_net_capital_gains_deduction",
        )
    ]

    class base(Reform):
        def apply(self):
            for variable in classes:
                self.update_variable(variable)

    return base


def cases():
    import numpy as np
    from policyengine_core.periods import instant
    from policyengine_core.reforms import Reform

    from policyengine_us import Simulation

    base = base_reform()

    def calc(situation, names, year=2025, reform=None):
        sim = Simulation(situation=situation, reform=reform)
        out = {}
        for name in names:
            try:
                value = sim.calculate(name, year)
                if hasattr(value, "decode_to_str"):
                    value = value.decode_to_str()
                out[name] = [
                    round(float(v), 2) if not isinstance(v, (str, np.str_)) else str(v)
                    for v in value
                ]
            except Exception as error:
                out[name] = f"{type(error).__name__}: {str(error)[:160]}"
        return out

    def show(label, situation, names=("nm_property_tax_rebate_eligible", "nm_property_tax_rebate"), year=2025):
        print("--", label, year, flush=True)
        print("   base", json.dumps(calc(situation, names, year, base)), flush=True)
        print("   new ", json.dumps(calc(situation, names, year)), flush=True)

    def house(people, units, marital=None, state="NM", year=2025, spm=None, households=None):
        y = lambda d: {k: ({str(year): v} if k != "members" else v) for k, v in d.items()}  # noqa: E731
        s = {
            "people": {k: y(v) for k, v in people.items()},
            "tax_units": {f"t{i}": y(u) for i, u in enumerate(units)},
            "households": households
            or {"h": y({"members": list(people), "state_code": state})},
        }
        if households:
            s["households"] = {k: y(v) for k, v in households.items()}
        if marital is not None:
            s["marital_units"] = {f"m{i}": {"members": m} for i, m in enumerate(marital)}
        if spm is not None:
            s["spm_units"] = {f"s{i}": y(u) for i, u in enumerate(spm)}
        return s

    def two(a, b, status=("SEPARATE", "SEPARATE"), marital="couple", mgi=(8_000, 8_000), **kw):
        units = []
        for name, st, m in zip("ab", status, mgi):
            unit = {"members": [name], "filing_status": st}
            if m is not None:
                unit["nm_modified_gross_income"] = m
            units.append(unit)
        marital = {"couple": [["a", "b"]], "apart": [["a"], ["b"]], None: None}[marital]
        return house({"a": a, "b": b}, units, marital, **kw)

    # 1. Description example, before, after and joint.
    show("example", two({"age": 65, "rent": 6_000}, {"age": 65}))
    show(
        "example joint",
        house(
            {"a": {"age": 65, "rent": 6_000}, "b": {"age": 65}},
            [{"members": ["a", "b"], "filing_status": "JOINT", "nm_modified_gross_income": 16_000}],
            [["a", "b"]],
        ),
    )
    # The same from employment income, no overrides.
    wages = {"age": 65, "employment_income": 8_000, "takes_up_ssi_if_eligible": False}
    names = (
        "nm_modified_gross_income",
        "nm_property_tax_rebate_eligible",
        "nm_property_tax_rebate",
        "nm_low_income_comprehensive_tax_rebate",
        "nm_refundable_credits",
        "nm_income_tax",
        "state_property_tax_credits",
    )
    show("wages 8,000 each, separate", two({**wages, "rent": 6_000}, wages, mgi=(None, None)), names)
    show(
        "wages 8,000 each, joint",
        house(
            {"a": {**wages, "rent": 6_000}, "b": wages},
            [{"members": ["a", "b"], "filing_status": "JOINT"}],
            [["a", "b"]],
        ),
        names,
    )

    # 2. Marital units left out.
    tax = {"age": 70, "real_estate_taxes": 200}
    show("two separate filers, marital units left out", two(tax, tax, marital=None))
    three = lambda marital: house(  # noqa: E731
        {"a": tax, "b": tax, "c": {"age": 90, "real_estate_taxes": 300}},
        [
            {"members": ["a"], "filing_status": "SEPARATE", "nm_modified_gross_income": 8_000},
            {"members": ["b"], "filing_status": "SEPARATE", "nm_modified_gross_income": 8_000},
            {"members": ["c"], "filing_status": "SINGLE", "nm_modified_gross_income": 8_000},
        ],
        marital,
    )
    show("separate couple and a parent, marital units given", three([["a", "b"], ["c"]]))
    show("separate couple and a parent, marital units left out", three(None))
    show("separate couple and a parent, all in one marital unit", three([["a", "b", "c"]]))
    for label, situation in (
        ("two people", two(tax, tax, marital=None)),
        ("three people", three(None)),
        ("two single filers", two(tax, tax, status=("SINGLE", "SINGLE"), marital=None)),
        ("people only", {"people": {"a": {"age": {"2025": 70}}, "b": {"age": {"2025": 68}}, "c": {"age": {"2025": 45}}}}),
    ):
        sim = Simulation(situation=situation)
        unit = sim.populations["marital_unit"]
        print("-- marital units when left out,", label, ": count", unit.count, "ids", list(map(int, unit.members_entity_id)), flush=True)

    # 3. Other statuses, other pairings.
    show("separate with a head-of-household spouse", two(tax, tax, status=("SEPARATE", "HEAD_OF_HOUSEHOLD")))
    show("two separate filers who are not a couple", two(tax, tax, marital="apart"))
    show("ages 65 and 60", two({"age": 65}, {"age": 60, "real_estate_taxes": 300}))
    show("ages 60 and 65, payer is older", two({"age": 60}, {"age": 65, "real_estate_taxes": 300}))
    show("ages 64 and 64", two({"age": 64, "real_estate_taxes": 300}, {"age": 64}))
    show("one spouse claimed elsewhere", two({**tax, "claimed_as_dependent_on_another_return": True}, tax))
    show("15,999 + 1 = 16,000", two(tax, tax, mgi=(15_999, 1)))
    show("15,999 + 2 = 16,001", two(tax, tax, mgi=(15_999, 2)))
    show("0 + 0", two(tax, tax, mgi=(0, 0)))
    show("nothing paid", two({"age": 70}, {"age": 70}))
    for status in ("SINGLE", "HEAD_OF_HOUSEHOLD", "SURVIVING_SPOUSE", "SEPARATE", "JOINT"):
        for payer in (
            {"rent": 5_000},
            {"pre_subsidy_rent": 5_000},
            {"real_estate_taxes": 10_000},
        ):
            show(
                f"one person, {status}, {payer}",
                house(
                    {"a": {"age": 70, **payer}},
                    [{"members": ["a"], "filing_status": status, "nm_modified_gross_income": 16_000}],
                    [["a"]],
                ),
            )

    # 4. Rent and subsidy.
    def renter(person, spm, extra=None):
        people = {"a": {"age": 70, **person}}
        if extra:
            people["k"] = extra
        return house(
            people,
            [{"members": list(people), "filing_status": "SINGLE", "nm_modified_gross_income": 16_000}],
            [[p] for p in people],
            spm=[{"members": list(people), **spm}],
        )

    look = ("rent", "nm_property_tax_rebate")
    show("gross 6,000, subsidy 1,500", renter({"pre_subsidy_rent": 6_000}, {"housing_assistance": 1_500}), look)
    show("gross 6,000, subsidy 6,000", renter({"pre_subsidy_rent": 6_000}, {"housing_assistance": 6_000}), look)
    show("net rent 4,500 entered, subsidy 1,500", renter({"rent": 4_500}, {"housing_assistance": 1_500}), look)
    show("net 4,500 and gross 6,000 entered", renter({"rent": 4_500, "pre_subsidy_rent": 6_000}, {"housing_assistance": 1_500}), look)
    show("child pays the rent", renter({}, {"housing_assistance": 1_500}, {"age": 10, "pre_subsidy_rent": 6_000}), look)
    show(
        "separate couple, one gross rent 6,000, subsidy 1,500",
        two({"age": 70, "pre_subsidy_rent": 6_000}, {"age": 70}, spm=[{"members": ["a", "b"], "housing_assistance": 1_500}]),
        look,
    )
    show(
        "modelled housing assistance",
        house(
            {"a": {"age": 70, "social_security_retirement": 9_000, "pre_subsidy_rent": 6_000}},
            [{"members": ["a"]}],
            [["a"]],
        ),
        ("housing_assistance", "rent", "nm_modified_gross_income", "nm_property_tax_rebate"),
    )

    # 5. Couples with dependents, several couples, two states.
    show(
        "two couples in one home",
        house(
            {"a": tax, "b": tax, "c": {"age": 70, "real_estate_taxes": 500}, "d": {"age": 66}},
            [
                {"members": [n], "filing_status": "SEPARATE", "nm_modified_gross_income": 4_000}
                for n in "abcd"
            ],
            [["a", "b"], ["c", "d"]],
        ),
    )
    show(
        "couple, child on one return",
        house(
            {"a": tax, "b": tax, "k": {"age": 12}},
            [
                {"members": ["a", "k"], "filing_status": "SEPARATE", "nm_modified_gross_income": 8_000},
                {"members": ["b"], "filing_status": "SEPARATE", "nm_modified_gross_income": 8_000},
            ],
            [["a", "b"], ["k"]],
        ),
    )
    show(
        "spouses in New Mexico and Texas households",
        house(
            {"a": {"age": 70}, "b": {"age": 70, "real_estate_taxes": 400, "employment_income": 90_000}},
            [
                {"members": ["a"], "filing_status": "SEPARATE"},
                {"members": ["b"], "filing_status": "SEPARATE"},
            ],
            [["a", "b"]],
            households={
                "h1": {"members": ["a"], "state_code": "NM"},
                "h2": {"members": ["b"], "state_code": "TX"},
            },
        ),
        ("nm_modified_gross_income", "nm_property_tax_rebate_eligible", "nm_property_tax_rebate"),
    )
    show("separate couple in Texas", two(tax, tax, state="TX"))

    # 6. Years.
    for year in (2019, 2020, 2021, 2022, 2024, 2026, 2030):
        show("couple paying 200 each", two(tax, tax, year=year), year=year)

    # 7. A reform of the new parameter.
    class whole(Reform):
        def apply(self):
            def change(parameters):
                p = parameters.gov.states.nm.tax.income.rebates.property_tax
                p.separate_filer_share.update(start=instant("2025-01-01"), value=0.25)
                return parameters

            self.modify_parameters(change)

    print("-- share 0.25 instead of 0.5", calc(two(tax, tax), ["nm_property_tax_rebate"], reform=whole))


def sample():
    """Statute written out by hand against the model, from person-level income."""
    import numpy as np

    from policyengine_us import Simulation

    rng = np.random.default_rng(718)
    base = base_reform()
    y = lambda v: {"2025": v}  # noqa: E731
    pick = lambda options: options[int(rng.integers(len(options)))]  # noqa: E731
    table = [20, 25, 30, 35, 40, 45, 50, 55, 60, 75, 90, 105, 120, 135, 150, 180]
    couples = []
    for _ in range(2_500):
        couples.append(
            [
                {
                    "age": int(pick([50, 64, 65, 71])),
                    "interest_income": float(pick([0, 400, 1_000, 3_500, 7_999.5, 8_000, 9_000])),
                    "social_security_retirement": float(pick([0, 0, 6_000, 8_000])),
                    "self_employment_income": float(pick([0, 0, -2_000, 1_000])),
                    "real_estate_taxes": float(pick([0, 0, 90, 215, 400])),
                    "pre_subsidy_rent": float(pick([0, 0, 2_000, 5_500])),
                    "takes_up_ssi_if_eligible": False,
                }
                for _ in range(2)
            ]
        )

    def build(separate):
        s = {k: {} for k in ("people", "tax_units", "marital_units", "spm_units", "families", "households")}
        for i, pair in enumerate(couples):
            ids = [f"p{i}_{j}" for j in range(2)]
            for name, facts in zip(ids, pair):
                s["people"][name] = {k: y(v) for k, v in facts.items()}
            s["marital_units"][f"m{i}"] = {"members": ids}
            s["families"][f"f{i}"] = {"members": ids}
            s["spm_units"][f"s{i}"] = {"members": ids, "housing_assistance": y(0), "tanf": y(0)}
            s["households"][f"h{i}"] = {"members": ids, "state_code": y("NM")}
            if separate:
                for name in ids:
                    s["tax_units"][f"t{name}"] = {"members": [name], "filing_status": y("SEPARATE")}
            else:
                s["tax_units"][f"t{i}"] = {"members": ids, "filing_status": y("JOINT")}
        return s

    names = ("nm_modified_gross_income", "nm_property_tax_rebate")
    sep_sim, joint_sim = Simulation(situation=build(True)), Simulation(situation=build(False))
    sep_mgi, sep = (np.array(sep_sim.calculate(n, 2025), dtype=float).reshape(-1, 2) for n in names)
    joint_mgi, joint = (np.array(joint_sim.calculate(n, 2025), dtype=float) for n in names)
    hand = []
    for pair in couples:
        mgi = sum(
            max(p[k], 0)
            for p in pair
            for k in ("interest_income", "social_security_retirement", "self_employment_income")
        )
        due = sum(p["real_estate_taxes"] + 0.06 * p["pre_subsidy_rent"] for p in pair)
        row = next((amount for i, amount in enumerate(table) if mgi <= 1_000 * (i + 1)), None)
        whole = 0 if row is None else min(max(due - row, 0), 250)
        hand.append([whole / 2 if p["age"] >= 65 else 0 for p in pair] + [whole if max(p["age"] for p in pair) >= 65 else 0, mgi])
    hand = np.array(hand)
    print("couples", len(couples), "positive separate rebates", int((sep > 0).sum()))
    print("largest gap: separate from statute", np.abs(sep - hand[:, :2]).max(), "joint from statute", np.abs(joint - hand[:, 2]).max())
    print("largest gap: income, joint from sum of separate", np.abs(joint_mgi - sep_mgi.sum(axis=1)).max(), "from hand", np.abs(joint_mgi - hand[:, 3]).max())
    old = np.array(Simulation(situation=build(True), reform=base).calculate("nm_property_tax_rebate", 2025), dtype=float).reshape(-1, 2)
    print("separate returns that change from main", int((np.abs(old - sep) > 0.005).sum()), "up", int((sep - old > 0.005).sum()), "down", int((old - sep > 0.005).sum()))

    # Capital gains deduction, against main's formula, several years.
    s = {k: {} for k in ("people", "tax_units", "marital_units", "spm_units", "families", "households")}
    for i in range(2_000):
        ids = [f"q{i}_{j}" for j in range(int(rng.integers(1, 6)))]
        years = ("2019", "2023", "2025")
        for name in ids:
            s["people"][name] = {
                "age": {yr: int(pick([8, 40, 70])) for yr in years},
                "long_term_capital_gains": {yr: float(pick([0, -5_000, 900, 30_000])) for yr in years},
                "short_term_capital_gains": {yr: float(pick([0, -4_000, 1_000])) for yr in years},
            }
        order = list(ids)
        rng.shuffle(order)
        cut = int(rng.integers(1, len(order) + 1))
        for j, members in enumerate([order[:cut], order[cut:]]):
            if members:
                s["tax_units"][f"u{i}_{j}"] = {
                    "members": members,
                    "filing_status": {yr: pick(["SEPARATE", "SEPARATE", "SEPARATE", "JOINT", "SINGLE"]) for yr in years},
                }
        mix = list(ids)
        rng.shuffle(mix)
        n = 0
        while mix:
            size = int(pick([1, 2, 2, 2, 3]))
            s["marital_units"][f"w{i}_{n}"] = {"members": mix[:size]}
            mix = mix[size:]
            n += 1
        s["families"][f"g{i}"] = {"members": ids}
        s["spm_units"][f"v{i}"] = {"members": ids}
        s["households"][f"k{i}"] = {"members": ids, "state_code": {yr: "NM" for yr in years}}
    new_sim, old_sim = Simulation(situation=s), Simulation(situation=s, reform=base)
    for yr in (2019, 2023, 2025):
        a = np.array(new_sim.calculate("nm_net_capital_gains_deduction", yr), dtype=float)
        b = np.array(old_sim.calculate("nm_net_capital_gains_deduction", yr), dtype=float)
        print("capital gains deduction", yr, "tax units", len(a), "positive", int((a > 0).sum()), "different from main", int((a != b).sum()))


def mutants():
    """The new YAML cases on main's formulas and with one rule taken out."""
    import contextlib
    import io

    from policyengine_us import CountryTaxBenefitSystem

    repo = find_repo()
    folder = repo / "policyengine_us/tests/policy/baseline/gov/states/nm/tax/income/rebates"
    import yaml

    where = pathlib.Path(sys.argv[2])
    where.mkdir(exist_ok=True)
    labels = {}
    for tag, path in (
        ("rebate", folder / "nm_property_tax_rebate.yaml"),
        ("eligibility", folder / "nm_property_tax_rebate_eligibility.yaml"),
        ("pushedbranch", HERE / "prhead_rebate.yaml"),
    ):
        for number, case in enumerate(yaml.safe_load(path.read_text())):
            file = where / f"{tag}_{number:02d}.yaml"
            file.write_text(yaml.safe_dump([case]))
            labels[f"{tag}_{number:02d}"] = case["name"]
    base = base_reform()
    for rule, system in (("new formulas", CountryTaxBenefitSystem()), ("main's formulas", base(CountryTaxBenefitSystem()))):
        text = io.StringIO()
        with contextlib.redirect_stdout(text), contextlib.redirect_stderr(text):
            run_yaml([str(where / f"{k}.yaml") for k in labels], system)
        failed = [line for line in text.getvalue().splitlines() if line.startswith("FAILED")]
        print("==", rule, ":", text.getvalue().strip().splitlines()[-1])
        for key, label in labels.items():
            if any(key in line for line in failed):
                print("   fails:", key, label)


mode = sys.argv[1] if len(sys.argv) > 1 else ""
if mode == "yaml":
    sys.exit(run_yaml([str(find_repo() / p) for p in sys.argv[2:]]))
elif mode == "pytest":
    sys.exit(run_pytest(sys.argv[2]))
elif mode:
    {"cases": cases, "sample": sample, "mutants": mutants}[mode]()
else:
    import tempfile

    T = "policyengine_us/tests/policy/baseline/gov/states"
    jobs = [
        ("cases", 400),
        ("sample", 40),
        ("mutants", 60),
        ("yaml", 4),
        ("yamlother", 4),
        ("pytest1", 4),
        ("pytest2", 4),
        ("pytest3", 4),
        ("pytest4", 4),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        commands = {
            "cases": ["cases"],
            "sample": ["sample"],
            "mutants": ["mutants", tmp + "/one"],
            "yaml": ["yaml", T + "/nm"],
            "yamlother": ["yaml", T + "/tax/property", T + "/household"],
            "pytest1": ["pytest", "policyengine_us/tests/core/test_claimable_filer_nm_invariants.py"],
            "pytest2": ["pytest", "policyengine_us/tests/test_parameter_files.py"],
            "pytest3": ["pytest", "policyengine_us/tests/test_household_spm_resource_parity.py"],
            "pytest4": ["pytest", "policyengine_us/tests/code_health"],
        }
        queue = list(jobs)
        while queue:
            now, queue = queue[:3], queue[3:]
            started = [(name, keep, child(*commands[name])) for name, keep in now]
            for name, keep, process in started:
                text, _ = process.communicate()
                lines = text.strip().splitlines()
                if process.returncode:
                    keep = max(keep, 60)
                print(f"######## {name}: exit {process.returncode}")
                print("\n".join(lines[-keep:]), flush=True)
