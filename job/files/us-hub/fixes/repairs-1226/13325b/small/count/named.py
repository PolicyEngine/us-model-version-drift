"""The households that the description names. Each: (label, state, year, more household entries, people, returns, couples)."""
UP = dict(takes_up_medicaid_if_eligible=True, takes_up_chip_if_eligible=True)
NO = dict(takes_up_medicaid_if_eligible=False, takes_up_chip_if_eligible=False)
NONE = dict(is_medicaid_eligible=False, is_chip_eligible=False, is_aca_eshi_eligible=False, is_medicare_eligible=False)
HEAD, SPOUSE, DEP = dict(is_tax_unit_head=True), dict(is_tax_unit_spouse=True), dict(is_tax_unit_dependent=True)
MULT = dict(county_str="MULTNOMAH_COUNTY_OR")
DC = dict(county_str="DISTRICT_OF_COLUMBIA_DC")
HENN = dict(county_str="HENNEPIN_COUNTY_MN")


def family(label, state, first, second=None, ages=(), more=None, year=2026, extra=None, single=False, people_extra=None, unit=None):
    p = {"parent1": dict(age=40, **HEAD, **UP, **first, **(people_extra or {}))}
    if not single: p["parent2"] = dict(age=38, **SPOUSE, **UP, **(second or {}), **(people_extra or {}))
    for i, a in enumerate(ages): p[f"child{i + 1}"] = dict(age=a, **DEP, **(NO if i == 0 else UP), **(people_extra or {}))
    return (label, state, year, more or {}, {**p, **(extra or {})}, {"return": dict(members=[*p, *(extra or {})], **(unit or {}))}, [] if single else [["parent1", "parent2"]])


def separate(label, state, a, b, child=None, more=None, other=None):
    p = {"parent1": dict(age=40, **HEAD, **a, **(other or {}))}
    if child: p["child1"] = dict(age=child, **DEP, **NO, **(other or {}))
    p["parent2"] = dict(age=38, **HEAD, **b, **(other or {}))
    s = dict(filing_status="SEPARATE", cohabitating_spouses=True)
    return (label, state, 2026, more or {}, p, {"return1": dict(members=[m for m in p if m != "parent2"], **s), "return2": dict(members=["parent2"], **s)}, [["parent1", "parent2"]])


def mother(label, state, wage, benefits, more=None, other=None, unit=None):
    return (label, state, 2026, more or {}, {"worker": dict(age=40, **HEAD, employment_income=wage, **(other or {})), "mother": dict(age=62, **DEP, social_security_retirement=benefits, **(other or {}))},
            {"return": dict(members=["worker", "mother"], **(unit or {}))}, [])


def student(label, wage, own, **s):
    if not own:
        return family(label, "OR", dict(employment_income=wage), extra={"student": dict(age=20, is_full_time_student=True, **DEP, **UP, **s)})
    no = dict(medicaid_claiming_tax_unit_id=0, claimed_as_dependent_on_another_return=False)
    p = {"parent1": dict(age=40, **HEAD, **UP, **no, employment_income=wage), "parent2": dict(age=38, **SPOUSE, **UP, **no),
         "student": dict(age=20, is_full_time_student=True, **HEAD, **UP, medicaid_claiming_tax_unit_id=1, claimed_as_dependent_on_another_return=True, **s)}
    return (label, "OR", 2026, {}, p, {"return1": dict(members=["parent1", "parent2"], tax_unit_id=1), "return2": dict(members=["student"], tax_unit_id=2)}, [["parent1", "parent2"]])


E = "employment_income"
loss = dict(taxable_interest_income=2000, short_term_capital_gains=-3000)
net = dict(short_term_capital_gains=-71000.05, long_term_capital_gains=70000.02)
seven_student = lambda wage: (lambda no: ("OR seven, student with an own return, %s" % wage, "OR", 2026, {}, {
    "parent1": dict(age=40, **HEAD, **NONE, **no, employment_income=wage), "parent2": dict(age=38, **SPOUSE, **NONE, **no, employment_income=15541.35),
    **{f"child{i}": dict(age=18 - i, **DEP, **NONE, **no) for i in (1, 2, 3, 4)},
    "student": dict(age=20, **HEAD, **NONE, employment_income=18035.62, medicaid_claiming_tax_unit_id=1, claimed_as_dependent_on_another_return=True)},
    {"return1": dict(members=["parent1", "parent2", "child1", "child2", "child3", "child4"], tax_unit_id=1), "return2": dict(members=["student"], tax_unit_id=2)}, [["parent1", "parent2"]]))(
    dict(medicaid_claiming_tax_unit_id=0, claimed_as_dependent_on_another_return=False))
expecting = lambda label, wage, ages, n, **k: family(label, "OR", {E: wage, "current_pregnancies": 0}, dict(is_pregnant=True, current_pregnancies=n), ages, **k)
HOMES = [
    family("OR ten, 89,216.41", "OR", {E: 89216.41}, ages=range(17, 9, -1), more=MULT), family("OR ten, 89,216.40", "OR", {E: 89216.40}, ages=range(17, 9, -1), more=MULT),
    family("OR seven, 66,553.21", "OR", {E: 33271.63}, {E: 33281.58}, range(17, 12, -1), MULT), family("OR seven, 66,553.20", "OR", {E: 33271.62}, {E: 33281.58}, range(17, 12, -1), MULT),
    family("OR six, 58,998.80", "OR", {E: 24099.88}, {E: 34898.92}, range(17, 13, -1), MULT),
    family("OR ten, profit", "OR", {E: 30001.25}, dict(self_employment_income=63716.59), range(17, 9, -1), MULT),
    seven_student(32976.24), seven_student(32976.23),
    family("OR seven, net loss", "OR", {E: 67553.23, **net}, ages=(16, 15, 14, 13, 12)), family("OR four, net loss", "OR", {E: 66999.98, "taxable_interest_income": 0.05, **net}, ages=(16, 15)),
    expecting("OR one expected, 43,890, county", 43890, (17,), 1, more=MULT), expecting("OR one expected, 43,889.90, county", 43889.90, (17,), 1, more=MULT), expecting("OR twins expected, 43,890, county", 43890, (), 2, more=MULT),
    expecting("OR twins expected, 43,890, none", 43890, (), 2, people_extra=NONE),
    separate("OR separate, 21,640.01 + 21,640", "OR", {E: 21640.01}, {E: 21640}, more=MULT), separate("OR separate, 27,320 each, child", "OR", {E: 27320}, {E: 27320}, 16),
    separate("DC separate, 21,579.86 + 21,700.15, child", "DC", {E: 21579.86}, {E: 21700.15}, 12, DC), separate("OR separate, 30,000 + 9,000", "OR", {E: 30000}, {E: 9000}, more=MULT),
    mother("OR worker 35,000 + mother 31,920.01", "OR", 35000, 31920.01, MULT), mother("OR worker 45,000 + mother 30,000", "OR", 45000, 30000, MULT), mother("OR worker 23,000 + mother 31,920", "OR", 23000, 31920, MULT),
    family("NY five, 96,700.00", "NY", {E: 66048.09, "taxable_interest_income": 268.34}, {E: 30383.57}, (17, 16, 15)), family("NY five, 96,700.01", "NY", {E: 65561.87, "taxable_interest_income": 329.41}, {E: 30808.73}, (17, 16, 15)),
    ("MN single 21,226.80, none", "MN", 2026, {}, {"parent1": dict(age=40, **HEAD, **NONE, employment_income=21226.80)}, {"return": dict(members=["parent1"])}, []),
    ("MN single 31,500", "MN", 2026, {}, {"parent1": dict(age=40, **HEAD, employment_income=31500)}, {"return": dict(members=["parent1"])}, []),
    separate("MN separate, 21,640.01 + 21,640", "MN", {E: 21640.01}, {E: 21640}, more=HENN), separate("MN separate, 14,034.15 + 14,747.06, none", "MN", {E: 14034.15}, {E: 14747.06}, more=HENN, other=NONE),
    family("MN 2025 three, 53,300", "MN", {E: 53013.37, "taxable_interest_income": 153.92, "tax_exempt_interest_income": 132.71}, ages=(17,), year=2025),
    family("MN 2016 three, 26,812.80, none", "MN", {E: 26812.80}, ages=(16,), year=2016, people_extra=NONE), family("MN 2016 nine, 59,916.50, none", "MN", {E: 59916.50}, ages=range(16, 9, -1), year=2016, people_extra=NONE),
    mother("MN worker 46,000 + mother 21,226.80, none", "MN", 46000, 21226.80, other={**UP, **NONE}), mother("MN worker 30,000 + mother 21,226.80, none", "MN", 30000, 21226.80, other={**UP, **NONE}),
    mother("MN worker 35,000 + mother 33,000", "MN", 35000, 33000),
    student("OR own return, 55,000, capital loss", 55000, True, **loss), student("OR own return, 55,500, capital loss", 55500, True, **loss), student("OR own return, 55,640, capital loss", 55640, True, **loss),
    student("OR own return, 55,640.01, capital loss", 55640.01, True, **loss), student("OR own return, 55,000, business loss", 55000, True, employment_income=18000, self_employment_income=-19000),
    *[student(f"OR one return, {w}, loss {x}", w, False, taxable_interest_income=2000, short_term_capital_gains=-x) for w, x in ((52640, .05), (52640.03, .05), (52640.05, .05), (52640.06, .05), (52640.03, .11))],
    family("OR one return, 58,000, loss 500, a child expected", "OR", dict(employment_income=58000), dict(is_pregnant=True, current_pregnancies=1), extra={"student": dict(age=20, is_full_time_student=True, **DEP, **UP, taxable_interest_income=2000, short_term_capital_gains=-500)}),
    family("OR one return, 58,000, loss 0.05, a child expected", "OR", dict(employment_income=58000), dict(is_pregnant=True, current_pregnancies=1), extra={"student": dict(age=20, is_full_time_student=True, **DEP, **UP, taxable_interest_income=2000, short_term_capital_gains=-.05)}),
    *[(f"OR own return, claimed teen, father {w}", "OR", 2026, {}, {"mother": dict(age=45, **HEAD, **UP, employment_income=125000, medicaid_claiming_tax_unit_id=0, claimed_as_dependent_on_another_return=False),
        "teen": dict(age=17, **DEP, **UP, employment_income=18000, medicaid_claiming_tax_unit_id=2, claimed_as_dependent_on_another_return=True), "father": dict(age=46, **HEAD, **UP, employment_income=w, medicaid_claiming_tax_unit_id=0, claimed_as_dependent_on_another_return=False)},
        {"return1": dict(members=["mother", "teen"], tax_unit_id=1), "return2": dict(members=["father"], tax_unit_id=2)}, []) for w in (25000, 26000)],
    ("OR own return, claimed teen, father 25280, mother 0.05", "OR", 2026, {}, {"mother": dict(age=45, **HEAD, **UP, taxable_interest_income=.05, medicaid_claiming_tax_unit_id=0, claimed_as_dependent_on_another_return=False),
        "teen": dict(age=17, **DEP, **UP, employment_income=18000, medicaid_claiming_tax_unit_id=2, claimed_as_dependent_on_another_return=True), "father": dict(age=46, **HEAD, **UP, employment_income=25280, medicaid_claiming_tax_unit_id=0, claimed_as_dependent_on_another_return=False)},
        {"return1": dict(members=["mother", "teen"], tax_unit_id=1), "return2": dict(members=["father"], tax_unit_id=2)}, []),
    *[("OR single, 20,000 + section 911 %s" % x, "OR", 2026, {}, {"parent1": dict(age=40, **HEAD, employment_income=20000)}, {"return": dict(members=["parent1"], section_911_excluded_income=x)}, []) for x in (11920, 11920.01)],
    *[("DC single, 31,820 + pickup %s" % x, "DC", 2026, {}, {"parent1": dict(age=40, **HEAD, employment_income=31820, md_famli_employer_pickup=x)}, {"return": dict(members=["parent1"])}, []) for x in (100, 100.01)],
    *[family("OR couple, reform, %s" % w, "OR", {E: w, "long_term_capital_gains": -1000}, unit={}) for w in (43280, 43280.01)],
]
