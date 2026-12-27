"""Named households: entries, and the lawful amount by hand."""

L, Y = "2025", "2026"


def spell(year, first, last, amount):
    return {f"{year}-{m:02}": amount if first <= m <= last else 0 for m in range(1, 13)}


def fall(amount, year=L):
    return {f"{year}-{m:02}": amount for m in (9, 10, 11)}


def adult(age, year=2026, crit=True, **entries):
    row = {"age": {str(year - 1): age - 1, str(year): age}}
    if crit:
        row["meets_ssi_disability_criteria"] = {str(year - 1): True, str(year): True}
    return {**row, **entries}


both = lambda v, w=None: {L: v, Y: v if w is None else w}
wages = lambda v, w=None: {"employment_income": both(v, w)}
VA2, VA1, MD = {L: "VA", Y: "VA"}, {Y: "VA"}, {L: "MD", Y: "VA"}
s25, s26 = spell(L, 1, 12, 509.5), spell(Y, 1, 12, 536.5)
full = {**fall(967), Y: 11928}
gone = {**fall(967), Y: 0}
Z25, Z26 = spell(L, 1, 12, 0), spell(Y, 1, 12, 0)

FUEL = [  # name, benefit year, people, state, lawful amount, extra
    ("SSI from January 2025 to March 2026, wages of $16,504.50 in 2026", 2026, [adult(37, **wages(12000, 16504.5), ssi={**s25, **spell(Y, 1, 3, 536.5)})], VA1, 359.50),
    ("SSI from January to November 2025", 2026, [adult(37, **wages(12000), ssi={**spell(L, 1, 11, 509.5), **Z26})], VA1, 359.50),
    ("Aged 45, SSI of $967 a month in all of 2025, no other income", 2026, [adult(45, ssi={L: 11604, Y: 0})], VA1, 387.16),
    ("Aged 40, SSI of $967 a month in all of 2025, wages of $0 in 2025 and $21,000 in 2026", 2026, [adult(40, **wages(0, 21000), ssi={L: 11604, Y: 0})], VA1, 387.16),
    ("The same, no entry for 2025 wages", 2026, [adult(40, employment_income={Y: 21000}, ssi={L: 11604, Y: 0})], VA1, 387.16),
    ("Student aged 16, blind, SSI of $967 a month in 2025, first job in 2026 pays $26,614", 2026, [adult(16, **wages(0, 26614), is_blind=both(True), is_full_time_student=both(True), ssi={L: 11604, **spell(Y, 1, 4, 994), "2026-05": 356.92})], VA2, 387.16),
    ("The same student, SSI calculated", 2026, [adult(16, **wages(0, 26614), is_blind=both(True), is_full_time_student=both(True))], VA2, 387.16),
    ("Aged 45, keeps SSI under section 1619(a), entered for both years", 2026, [adult(45, **wages(19800, 21000), ssi={**spell(L, 1, 12, 184.5), **spell(Y, 1, 12, 161.5)}, ssi_section_1619a_continuing_recipient=both(True))], VA1, 339.75),
    ("The same, section 1619(a) entered for 2026 only", 2026, [adult(45, **wages(19800, 21000), ssi={**spell(L, 1, 12, 184.5), **spell(Y, 1, 12, 161.5)}, ssi_section_1619a_continuing_recipient={Y: True})], VA1, 339.75),
    ("Married couple with SSI of $725 each in 2025, one earns $40,000 in 2026", 2026, [adult(40, **wages(0, 40000), ssi={L: 8700, Y: 0}), adult(45, ssi={L: 8700, Y: 0})], VA1, 379.26, "couple"),
    ("SSI in all of 2025 and 2026", 2026, [adult(37, **wages(12000), ssi={**s25, **s26})], VA1, 359.50),
    ("No SSI", 2026, [adult(37, **wages(12000), ssi={**Z25, **Z26})], VA1, 320.00),
    ("SSI in October and November 2025 only", 2026, [adult(37, **wages(12000), ssi={**spell(L, 10, 11, 509.5), **Z26})], VA1, "387.16 or 359.50"),
    ("SSI in October 2025 only", 2026, [adult(37, **wages(12000), ssi={**spell(L, 10, 10, 509.5), **Z26})], VA1, "387.16 or 300.24"),
    ("SSI from July 2026", 2026, [adult(37, **wages(12000), ssi={**Z25, **spell(Y, 7, 12, 536.5)})], VA1, 320.00),
    ("Aged 45, no other income, SSI of $994 a month from January 2026", 2026, [adult(45, ssi={L: 0, Y: 11928})], VA1, 367.40),
    ("Mother aged 57, SSI of $994 a month from January 2026, daughter aged 25 earns $20,000 a year", 2026, [adult(57, ssi={L: 0, Y: 11928}), adult(25, crit=False, **wages(20000), ssi={L: 0, Y: 0})], VA1, 308.15),
    ("Aged 40, earned $30,000 until June 2025, full SSI from August 2025", 2026, [adult(40, **wages(30000, 0), ssi={**spell(L, 8, 12, 967), Y: 11928})], VA1, 387.16),
    ("SSI in all of 2014 and 2015, no other income", 2015, [adult(40, 2015, ssi={"2014": 8652, "2015": 8796})], {"2014": "VA", "2015": "VA"}, 414.19),
    ("SSI in fall 2014, $40,000 in 2015", 2015, [adult(40, 2015, employment_income={"2014": 0, "2015": 40000}, ssi={**fall(721, 2014), "2015": 0})], {"2014": "VA", "2015": "VA"}, 414.19),
    ("SSI in fall 2015, $40,000 in 2016", 2016, [adult(40, 2016, employment_income={"2015": 0, "2016": 40000}, ssi={**fall(733, 2015), "2016": 0})], {"2015": "VA", "2016": "VA"}, 414.19),
    ("SSI in fall 2024, $40,000 in 2025", 2025, [adult(40, 2025, employment_income={"2024": 0, "2025": 40000}, ssi={**fall(943, 2024), "2025": 0})], {"2024": "VA", "2025": "VA"}, 444.10),
    ("SSI in fall 2026, $40,000 in 2027", 2027, [adult(40, 2027, employment_income={"2026": 0, "2027": 40000}, ssi={**fall(994, 2026), "2027": 0})], {"2026": "VA", "2027": "VA"}, 387.16),
    ("SSI in Maryland last fall, entered, $40,000 in Virginia in 2026", 2026, [adult(41, **wages(0, 40000), ssi=gone)], MD, 0.0),
    ("The same, no state entered for 2025", 2026, [adult(41, **wages(0, 40000), ssi=gone)], VA1, "387.16 if it lived in Virginia, 0 if not"),
    ("The same, Virginia entered for both years", 2026, [adult(41, **wages(0, 40000), ssi=gone)], VA2, 387.16),
    ("Mother with SSI and child aged 10 in Maryland last fall, entered, $40,000 in 2026", 2026, [adult(41, **wages(0, 40000), ssi=gone), adult(10, crit=False)], MD, 0.0, "tanf"),
    ("Full SSI, general assistance of $500 a month for 2026 only, there last fall", 2026, [adult(46, general_assistance={Y: 6000}, ssi=full)], VA2, 359.50),
    ("The same, entered for both years", 2026, [adult(46, general_assistance=both(6000), ssi=full)], VA2, 359.50),
    ("The same, new in 2026 and entered as zero for 2025", 2026, [adult(46, general_assistance=both(0, 6000), ssi=full)], VA2, 387.16),
    ("Full SSI, partnership income of $600 a month for 2026 only, there last fall", 2026, [adult(46, partnership_s_corp_income={Y: 7200}, ssi=full)], VA2, 359.50),
    ("The same, entered for both years", 2026, [adult(46, partnership_s_corp_income=both(7200), ssi=full)], VA2, 359.50),
    ("Full SSI, self-employment of $85 a month for 2026 only, there last fall", 2026, [adult(46, self_employment_income={Y: 1020}, ssi=full)], VA2, 379.26),
    ("The same, entered for both years", 2026, [adult(46, self_employment_income=both(1020), ssi=full)], VA2, 379.26),
    ("Mother with full SSI and child aged 10, child support of $300 a month for 2026 only, there last fall", 2026, [adult(41, child_support_received={Y: 3600}, ssi=full), adult(10, crit=False)], VA2, 387.16, "tanf"),
    ("The same, entered for both years", 2026, [adult(41, child_support_received=both(3600), ssi=full), adult(10, crit=False)], VA2, 387.16, "tanf"),
    ("Veterans benefits of $500 a month, wages of $85 a month for 2026 only, there last fall", 2026, [adult(46, veterans_benefits=both(6000), employment_income={Y: 1020}, ssi={**fall(487), Y: 6168})], VA2, 379.26),
    ("The same, wages entered for both years", 2026, [adult(46, veterans_benefits=both(6000), **wages(1020), ssi={**fall(487), Y: 6168})], VA2, 379.26),
    ("Wages of $800 a month in both years, general assistance of $500 a month for 2026 only, there last fall", 2026, [adult(46, **wages(9600), general_assistance={Y: 6000}, ssi={**fall(609.5), Y: 7638})], VA2, 331.85),
    ("The same, entered for both years", 2026, [adult(46, **wages(9600), general_assistance=both(6000), ssi={**fall(609.5), Y: 7638})], VA2, 331.85),
    ("Two brothers on SSI with wages and a third adult, a dollar over the limit last fall", 2026, [adult(40, **wages(16944, 10000), ssi={**fall(303.5), Y: 7438}), adult(45, **wages(16944, 10000), ssi={**fall(303.5), Y: 7438}), adult(31, crit=False)], VA2, 0.0),
    ("The same, a dollar under the limit", 2026, [adult(40, **wages(16932, 10000), ssi={**fall(304), Y: 7438}), adult(45, **wages(16932, 10000), ssi={**fall(304), Y: 7438}), adult(31, crit=False)], VA2, 343.70),
    ("SSI last fall, $40,000 in 2026, partner without status and without income", 2026, [adult(41, **wages(0, 40000), ssi=gone), adult(42, crit=False, immigration_status=both("UNDOCUMENTED"))], VA2, 387.16),
    ("Grandmother aged 66 with SSI last fall and $40,000 in 2026, grandchild aged 10", 2026, [adult(66, crit=False, **wages(0, 40000), ssi=gone), adult(10, crit=False)], VA2, 418.76, "tanf"),
    ("SSI from January 2025 to April 2026, no entry for 2025 wages, wages of $15,000 in 2026", 2026, [adult(37, employment_income={Y: 15000}, ssi={L: 11604, **spell(Y, 1, 4, 994)})], VA1, 387.16),
    ("SSI last fall until April 2026, general assistance of $500 a month in both years, wages of $8,000 in 2026", 2026, [adult(46, **wages(0, 8000), general_assistance=both(6000), ssi={**fall(967), **spell(Y, 1, 4, 994)})], VA2, 359.50),
    ("Largest: aged 62, SSI last fall, $80,000 in 2026, with five adults without income, Rockingham County, no state entered for 2025", 2026, [adult(62, **wages(0, 80000), ssi=gone)] + [adult(30, crit=False)] * 5, VA1, "485.92 if it lived in Virginia, 0 if not", "mountain"),
    ("The same for 2025", 2025, [adult(62, 2025, employment_income={"2024": 0, "2025": 80000}, ssi={**fall(943, 2024), "2025": 0})] + [adult(30, 2025, crit=False)] * 5, {"2025": "VA"}, "557.39 if it lived in Virginia, 0 if not", "mountain"),
    ("The same for 2024", 2024, [adult(62, 2024, employment_income={"2023": 0, "2024": 80000}, ssi={**fall(914, 2023), "2024": 0})] + [adult(30, 2024, crit=False)] * 5, {"2024": "VA"}, "609.72 if it lived in Virginia, 0 if not", "mountain"),
    ("The same for 2023", 2023, [adult(62, 2023, employment_income={"2022": 0, "2023": 80000}, ssi={**fall(841, 2022), "2023": 0})] + [adult(30, 2023, crit=False)] * 5, {"2023": "VA"}, "519.85 if it lived in Virginia, 0 if not", "mountain"),
    ("Only 2026 entered, full SSI and general assistance of $500 a month", 2026, [{"age": {Y: 46}, "meets_ssi_disability_criteria": {Y: True}, "ssi": {Y: 11928}, "general_assistance": {Y: 6000}}], VA1, 359.50),
]


def cool(age, ssi, bill=1200, **more):
    return [{"age": {Y: age}, "meets_ssi_disability_criteria": {Y: True}, "employment_income": {Y: 12000}, "ssi": ssi, **more}], bill


def siblings(pay, first, second, bill):
    return [adult(38, ssi=first), adult(41, ssi=second), adult(44, crit=False, employment_income={Y: pay}, ssi=spell(Y, 1, 0, 0))], bill


def earners(*rows):
    return [{"age": {Y: age}, **({"employment_income": {Y: pay}} if pay else {})} for age, pay in rows], 160


COOL = [
    ("S1 Three siblings, $38,004, SSI of $994 from May to July and in July, bill of $160", *siblings(38004, spell(Y, 5, 7, 994), spell(Y, 7, 7, 994), 160), 0.0),
    ("S1b The same, bill of $1,200", *siblings(38004, spell(Y, 5, 7, 994), spell(Y, 7, 7, 994), 1200), 0.0),
    ("S2 The same three, $33,000, SSI from May to November and in July and August, bill of $160", *siblings(33000, spell(Y, 5, 11, 994), spell(Y, 7, 8, 994), 160), 0.0),
    ("S5 Three siblings, $2,521 a month, SSI of $994 from May to December and from July to October", *siblings(30252, spell(Y, 5, 12, 994), spell(Y, 7, 10, 994), 1200), 365.0),
    ("S6 The same, $2,522 a month, second SSI of $991", *siblings(30264, spell(Y, 5, 12, 994), spell(Y, 7, 10, 991), 1200), 0.0),
    ("S3 Earners of 62, 38 and 36, $9,606.00, $13,566.12 and $18,407.88, bill of $160", *earners((62, 9606), (38, 13566.12), (36, 18407.88)), 0.0),
    ("S4 Couple with a child of 5, $13,560.12 and $27,419.88, bill of $160", *earners((35, 13560.12), (34, 27419.88), (5, 0)), 160.0),
    ("S4c The same, a cent more", *earners((35, 13560.12), (34, 27419.89), (5, 0)), 160.0),
    ("S4d Couple with a child of 5, $13,002 and $27,978, bill of $160", *earners((35, 13002), (34, 27978), (5, 0)), 0.0),
    ("SSI from July, $365 or more owed", *cool(40, spell(Y, 7, 12, 536.5)), 365.0),
    ("SSI from July, every bill paid at once, two more bills by August 15", *cool(40, spell(Y, 7, 12, 536.5)), 200.0),
    ("SSI from July, account paid and no further bill by August 15", *cool(40, spell(Y, 7, 12, 536.5)), 0.0),
    ("SSI from August, $365 or more owed", *cool(40, spell(Y, 8, 12, 536.5)), 365.0),
    ("SSI from August, one bill", *cool(40, spell(Y, 8, 12, 536.5)), 100.0),
    ("SSI from August, account paid and no further bill by August 15", *cool(40, spell(Y, 8, 12, 536.5)), 0.0),
    ("SSI from June, $365 or more owed", *cool(40, spell(Y, 6, 12, 536.5)), 365.0),
    ("SSI from June, three bills", *cool(40, spell(Y, 6, 12, 536.5)), 300.0),
    ("SSI from January to May", *cool(40, spell(Y, 1, 5, 536.5)), 0.0),
    ("SSI from September", *cool(40, spell(Y, 9, 12, 536.5)), 0.0),
    ("Disabled, no SSI", *cool(40, spell(Y, 1, 12, 0), is_disabled={Y: True}), 365.0),
    ("Aged 62, SSI from July", *cool(62, spell(Y, 7, 12, 536.5)), 365.0),
    ("Couple with a child aged 4, wages of $11,773.62 and $29,206.38, exactly the limit of $40,980", [{"age": {Y: 30}, "employment_income": {Y: 11773.62}}, {"age": {Y: 31}, "employment_income": {Y: 29206.38}}, {"age": {Y: 4}}], 1800, 365.0),
]


def single(people, state, year, extra="", bill=None):
    names = [f"p{i}" for i in range(len(people))]
    last, now = str(year - 1), str(year)
    unit = {"members": names, "heating_type": {now: "NATURAL_GAS"}, "gas_expense": {now: 850}}
    if extra in ("tanf", "mountain") or bill:
        unit["tanf"] = {last: 0, now: 0}
    if bill:
        unit = {"members": names, "has_cooling_expense": {now: True}, "pre_subsidy_electricity_expense": {now: bill}, "tanf": {last: 0, now: 0}}
    return {
        "people": dict(zip(names, people)),
        "marital_units": {"m": {"members": names}} if extra == "couple" else {f"m{n}": {"members": [n]} for n in names},
        "spm_units": {"s": unit}, "tax_units": {"t": {"members": names}}, "families": {"f": {"members": names}},
        "households": {"h": {"members": names, "state_code": state, "county": {now: "ROCKINGHAM_COUNTY_VA" if extra == "mountain" else "FAIRFAX_COUNTY_VA"}}},
    }
