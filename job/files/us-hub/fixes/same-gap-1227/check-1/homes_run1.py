"""True families and every true way to enter them. The amount by law is worked out by hand from the rule each change quotes."""
import itertools, math

Y = "2026"
PR = {
    11529: ("ct_ssp", "CT", "4811dd78ac34743993222f465ae2122d1d926bd8", "e5f43891108ddefe07fde9817f33979efeea7ca3"),
    11624: ("wa_wccc", "WA", "ee1d8830c0711f2389dcbbb9fa1d583e6cabd249", "b53bb5a24db34b275ed61c635e99840ace7ed568"),
    11609: ("il_pfae", "IL", "bb014b9bb31684d58b507ecceb55b1e627a7f5b5", "19982fdf16a4ec40974083368819c3158bb41421"),
    13192: ("ms_tanf", "MS", "e6bf5f61c6b79e65b1c326cd1867719dd64b3497", "70314e4cc949efeecc057d4095387da08d4ea2db"),
    13248: ("dc_tanf", "DC", "fdd562c4d83bc27d2ca88ee546af39d9755eb7d9", "dcee96de5c67bae12d63a5778285944d425d07ea"),
    13211: ("wa_tanf", "WA", "9e16fadadc63dd58fc4d2e1f21719f61cb7d6514", "0ac91d3920876cef50c067d61ae5d92494479e85"),
}
MAIN = "ef7a17f70f204b50a2faabc86fedf88c5f4ed8dd"
# Every fact of a program's homes is entered for every person, with a true zero where there is none.
FACTS = {
    11529: ("taxable_pension_income", "rent", "ssi_receives_shelter_from_others_in_household"),
    11624: ("employment_income", "is_in_k12_school"),
    11609: ("employment_income", "is_full_time_student"),
    13192: ("employment_income", "weekly_hours_worked", "is_disabled", "ssi"),
    13248: ("employment_income", "weekly_hours_worked", "is_disabled", "ssi"),
    13211: ("employment_income", "self_employment_income", "child_support_expense", "receives_ssi", "social_security_disability", "is_full_time_student", "is_in_secondary_school"),
}
FLAGS = {"ssi_receives_shelter_from_others_in_household", "is_in_k12_school", "is_full_time_student", "is_disabled", "receives_ssi", "is_in_secondary_school"}
HAS_FORMULA = {"is_tax_unit_head", "is_tax_unit_spouse", "is_tax_unit_dependent", "ssi", "employment_income"}


def fam(label, kind, people, law, married=False, own=None, parents=None, rel=None, apart_spm=(), dep=(), forms=None):
    """people: key -> (age, facts). M is the mother and C, D are children. X is the other adult. parents: child -> true parents, None = lives elsewhere."""
    return dict(label=label, kind=kind, people=people, law=law, married=married, own=own or {}, parents=parents or {}, rel=rel or {}, apart_spm=apart_spm, dep=dep, forms=forms)


def wage(month, hours=0, **more):
    return dict(employment_income=month * 12, weekly_hours_worked=hours, **more)


def ms(size, gross, net):
    need, most = {1: 339, 2: 460, 3: 581, 4: 702}[size], {1: 200, 2: 236, 3: 260, 4: 284}[size]
    grant = min(math.floor(0.6 * (need - net)), most)
    return 12 * grant if gross <= math.floor(1.85 * need) and grant >= 10 else 0


def ms_homes():
    net = lambda w: max(w - 90, 0)
    for word, married in (("married", True), ("unmarried", False)):
        for m, mh, x, xh in ((0, 0, 0, 0), (0, 0, 600, 20), (0, 0, 2500, 40), (400, 15, 0, 0)):
            yield fam(f"{word} parents, child 8; mother {m}, father {x}", "couple" if married else "partners",
                      {"M": (34, wage(m, mh)), "X": (36, wage(x, xh)), "C": (8, {})}, ms(3, m + x, net(m) + net(x)), married,
                      {"M": 1, "X": 1}, {"C": ("M", "X")}, None if married else {"X": False}, dep=[k for k, w in (("M", m), ("X", x)) if w * 12 < 5000])
    for g, gh, m, mh in ((0, 0, 0, 0), (1800, 40, 0, 0), (0, 0, 400, 15), (1800, 40, 400, 15)):
        yield fam(f"grandmother 50, daughter 25, her child 4; grandmother {g}, daughter {m}", "elder",
                  {"X": (50, wage(g, gh)), "M": (25, wage(m, mh)), "C": (4, {})}, ms(2, m, net(m)), own={"M": 1, "X": 1}, parents={"C": ("M", None), "M": ("X", None)}, dep=["M"] if m * 12 < 5000 else [])
    for m, mh, s, sh in ((0, 0, 0, 0), (0, 0, 1800, 40), (400, 15, 0, 0)):
        yield fam(f"sisters 30 and 27, child 6 of the older; mother {m}, sister {s}", "sisters",
                  {"M": (30, wage(m, mh)), "X": (27, wage(s, sh)), "C": (6, {})}, ms(2, m, net(m)), own={"M": 1}, parents={"C": ("M", None), "M": (None, None), "X": (None, None)}, dep=[k for k, w in (("M", m), ("X", s)) if w * 12 < 5000])
    yield fam("parent 30 and an unrelated roommate who earns 1800, child 6", "room",
              {"M": (30, {}), "X": (31, wage(1800, 40)), "C": (6, {})}, ms(2, 0, 0), own={"M": 1}, parents={"C": ("M", None)}, apart_spm=["X"])
    for x, xh in ((0, 0), (300, 10), (1500, 40)):
        # A stepparent stays out. What the wages less $90 leave above the own need of $339 counts.
        deemed = max(net(x) - 339, 0)
        yield fam(f"mother without pay, stepfather {x}, her child 8", "couple",
                  {"M": (34, {}), "X": (36, wage(x, xh)), "C": (8, {})}, ms(2, deemed, deemed), True, {"M": 1}, {"C": ("M", None)}, dep=[])
    for x, m, kids in ((900, 0, 1), (1500, 400, 1), (1500, 0, 2)):
        deemed = max(net(x) - 339, 0)
        people = {"M": (34, wage(m, 15 if m else 0)), "X": (36, wage(x, 40)), "C": (8, {})} | ({"D": (5, {})} if kids == 2 else {})
        yield fam(f"mother {m}, stepfather {x}, her {kids} child(ren) without his", "couple", people, ms(1 + kids, m + deemed, net(m) + deemed), True, {"M": kids},
                  {k: ("M", None) for k in ("C", "D")[:kids]})
    on_ssi = dict(is_disabled=True, ssi=9600)
    for word, married in (("married", True), ("unmarried", False)):
        for m, mh in ((0, 0), (400, 15)):
            yield fam(f"{word} parents, child 8; father on SSI, mother {m}", "couple" if married else "partners", {"M": (34, wage(m, mh)), "X": (36, on_ssi), "C": (8, {})}, ms(2, m, net(m)), married,
                      {"M": 1, "X": 1}, {"C": ("M", "X")}, None if married else {"X": False}, dep=["X"])
    yield fam("grandmother 50 on SSI, daughter 25, her child 4", "elder", {"X": (50, on_ssi), "M": (25, {}), "C": (4, {})}, ms(2, 0, 0), own={"M": 1, "X": 1}, parents={"C": ("M", None), "M": ("X", None)}, dep=["M"])
    yield fam("sisters 30 and 27, child 6 of the older; sister on SSI", "sisters", {"M": (30, {}), "X": (27, on_ssi), "C": (6, {})}, ms(2, 0, 0), own={"M": 1}, parents={"C": ("M", None), "M": (None, None), "X": (None, None)}, dep=["X"])
    for x, xh in ((0, 0), (600, 20)):
        yield fam(f"unmarried parents, common child 3, her child 8; mother 0, father {x}", "partners",
                  {"M": (34, {}), "X": (36, wage(x, xh)), "C": (3, {}), "D": (8, {})}, ms(4, x, net(x)), False,
                  {"M": 2, "X": 1}, {"C": ("M", "X"), "D": ("M", None)}, {"X": False}, dep=["M"] + (["X"] if x * 12 < 5000 else []))


def dc_homes():
    std = {1: 504, 2: 629, 3: 803}
    ssi = dict(is_disabled=True, ssi=9600)
    work = wage(460, 35)
    law = lambda size, workers: 12 * max(std[size] - workers * 300, 0)
    for word, married in (("married", True), ("unmarried", False)):
        kind, rel = ("couple", None) if married else ("partners", {"X": False})
        two = dict(married=married, own={"M": 1, "X": 1}, parents={"C": ("M", "X")})
        yield fam(f"{word} parents, child 8; father on SSI, mother 460", kind, {"M": (34, work), "X": (36, ssi), "C": (8, {})}, law(2, 1), dep=["X"], **two)
        yield fam(f"{word} parents, child 8; mother on SSI, father 460", kind, {"M": (34, ssi), "X": (36, work), "C": (8, {})}, law(2, 1), dep=["M"], **two)
        yield fam(f"{word} parents, child 8; both 460, nobody on SSI", kind, {"M": (34, work), "X": (36, work), "C": (8, {})}, law(3, 2), **two)
    yield fam("unmarried parents, common child 3, her child 10; father on SSI, mother 460", "partners",
              {"M": (34, work), "X": (36, ssi), "C": (3, {}), "D": (10, {})}, law(3, 1), own={"M": 2, "X": 1}, parents={"C": ("M", "X"), "D": ("M", None)}, dep=["X"])
    yield fam("unmarried parents, common child 3, her child 10; mother on SSI, father 460", "partners",
              {"M": (34, ssi), "X": (36, work), "C": (3, {}), "D": (10, {})}, law(3, 1), own={"M": 2, "X": 1}, parents={"C": ("M", "X"), "D": ("M", None)}, dep=["M"])
    three = dict(own={"M": 1, "X": 1}, parents={"C": ("M", None), "M": ("X", None)})
    yield fam("grandmother 59 on SSI, daughter 28 with 460, her child 8", "elder", {"X": (59, ssi), "M": (28, work), "C": (8, {})}, law(2, 1), **three)
    # The child alone: the mother is on SSI, and the grandmother is in the unit only on request.
    yield fam("grandmother 59 with 460, daughter 28 on SSI, her child 8", "elder", {"X": (59, work), "M": (28, ssi), "C": (8, {})}, law(1, 0), dep=["M"], **three)
    yield fam("grandmother 59 with 459, daughter 28 on SSI, her child 8", "elder", {"X": (59, wage(459, 35)), "M": (28, ssi), "C": (8, {})}, law(1, 0), dep=["M"], **three)
    yield fam("grandmother 59 with 1500, daughter 28 on SSI, her child 8", "elder", {"X": (59, wage(1500, 35)), "M": (28, ssi), "C": (8, {})}, law(1, 0), dep=["M"], **three)
    yield fam("unmarried parents, child 8; mother on SSI, father 1500", "partners", {"M": (34, ssi), "X": (36, wage(1500, 35)), "C": (8, {})}, 0, own={"M": 1, "X": 1}, parents={"C": ("M", "X")}, dep=["M"])
    yield fam("unmarried parents, child 8; father on SSI, mother without work, not enrolled", "partners", {"M": (34, {}), "X": (36, ssi), "C": (8, {})}, 0, own={"M": 1, "X": 1}, parents={"C": ("M", "X")}, dep=["M", "X"])
    sis = dict(own={"M": 1}, parents={"C": ("M", None), "M": (None, None), "X": (None, None)})
    yield fam("sisters 30 and 27, child 8 of the older; mother 460, sister on SSI", "sisters", {"M": (30, work), "X": (27, ssi), "C": (8, {})}, law(2, 1), dep=["X"], **sis)
    yield fam("sisters 30 and 27, child 8 of the older; mother on SSI, sister 460", "sisters", {"M": (30, ssi), "X": (27, work), "C": (8, {})}, law(1, 0), dep=["M"], **sis)
    yield fam("parent 30 with 460 and an unrelated roommate on SSI, child 8", "room", {"M": (30, work), "X": (31, ssi), "C": (8, {})}, law(2, 1), own={"M": 1}, parents={"C": ("M", None)}, apart_spm=["X"])
    yield fam("mother 460, stepfather on SSI, her child 8", "couple", {"M": (34, work), "X": (36, ssi), "C": (8, {})}, law(2, 1), True, {"M": 1}, {"C": ("M", None)})


def wa_homes():
    std = {1: 450, 2: 570, 3: 706, 4: 833}
    half = lambda w: max(w - 500, 0) / 2
    def grant(size, income):
        g = math.floor(std[size] - income + 1e-9)
        return 12 * g if g >= 10 else 0
    on_ssi = dict(receives_ssi=True)
    for word, married in (("married", True), ("unmarried", False)):
        kind = "couple" if married else "partners"
        two = dict(married=married, own={"M": 1, "X": 1}, parents={"C": ("M", "X")})
        home = lambda text, m, x, law, dep=(): fam(f"{word} parents, child 8; {text}", kind, {"M": (34, m), "X": (36, x), "C": (8, {})}, law, dep=dep, **two)
        yield home("no income", {}, {}, grant(3, 0), ["M", "X"])
        yield home("father 1400", {}, wage(1400), grant(3, half(1400)), ["M"])
        yield home("father 1400, he pays 100 of support", {}, wage(1400, child_support_expense=1200), grant(3, half(1400) - 100), ["M"])
        yield home("father 1100 and a business loss of 300", {}, wage(1100, self_employment_income=-3600), grant(3, half(1100)), ["M"])
        # Somebody on SSI is out. The difference between the standards comes off the other parent's income.
        yield home("mother on SSI, father 1000", on_ssi, wage(1000), grant(2, max(half(1000) - 136, 0)), ["M"])
        yield home("father on SSI, mother 1000", wage(1000), on_ssi, grant(2, max(half(1000) - 136, 0)), ["X"])
    three = dict(own={"M": 1, "X": 1}, parents={"C": ("M", None), "M": ("X", None)})
    for g, m in ((0, 0), (1000, 0), (0, 1000)):
        yield fam(f"grandmother 50, daughter 25, her child 4; grandmother {g}, daughter {m}", "elder", {"X": (50, wage(g)), "M": (25, wage(m)), "C": (4, {})}, grant(2, half(m)), dep=["M"] if not m else [], **three)
    yield fam("grandmother 50 with 1400 who pays 100 of support, daughter 25, her child 4", "elder", {"X": (50, wage(1400, child_support_expense=1200)), "M": (25, {}), "C": (4, {})}, grant(2, 0), dep=["M"], **three)
    yield fam("grandmother 50 with 1100 and a business loss of 300, daughter 25, her child 4", "elder", {"X": (50, wage(1100, self_employment_income=-3600)), "M": (25, {}), "C": (4, {})}, grant(2, 0), dep=["M"], **three)
    yield fam("grandmother 50 on SSI, daughter 25 with 1000, her child 4", "elder", {"X": (50, on_ssi), "M": (25, wage(1000)), "C": (4, {})}, grant(2, half(1000)), **three)
    for word, married in (("married", True), ("unmarried", False)):
        yield fam(f"{word} parents on SSI, child 8", "couple" if married else "partners", {"M": (34, on_ssi), "X": (36, on_ssi), "C": (8, {})}, grant(1, 0), married, {"M": 1, "X": 1}, {"C": ("M", "X")}, dep=["M", "X"])
    pupil = wage(700, is_full_time_student=True, is_in_secondary_school=True)
    yield fam("grandmother 50, daughter 19 in high school with 700, her child 3", "elder", {"X": (50, {}), "M": (19, pupil), "C": (3, {})}, grant(2, half(700)), dep=["M"], **three)
    yield fam("mother 40 without pay, her son 19 in high school with 700, her child 3", "siblings", {"M": (40, {}), "X": (19, pupil), "C": (3, {})}, grant(3, 0),
              own={"M": 2}, parents={"C": ("M", None), "X": ("M", None)}, dep=["X"])
    old = dict(receives_ssi=True, social_security_disability=3600)
    yield fam("grandmother 52, daughter 30 on SSI with 300 of Social Security, her child 5", "elder", {"X": (52, {}), "M": (30, old), "C": (5, {})}, grant(2, 300), dep=["M"], **three)
    yield fam("mother 52, daughter 30 on SSI with 300 of Social Security, the mother's child 5", "siblings", {"M": (52, {}), "X": (30, old), "C": (5, {})}, grant(2, 0),
              own={"M": 2}, parents={"C": ("M", None), "X": ("M", None)}, dep=["X"])
    sis = dict(own={"M": 1}, parents={"C": ("M", None), "M": (None, None), "X": (None, None)})
    for m, s in ((0, 1000), (1000, 0)):
        yield fam(f"sisters 30 and 27, child 6 of the older; mother {m}, sister {s}", "sisters", {"M": (30, wage(m)), "X": (27, wage(s)), "C": (6, {})}, grant(2, half(m)), dep=["M"] if not m else ["X"], **sis)
    yield fam("parent 30 without pay and an unrelated roommate with 1400, child 6", "room", {"M": (30, {}), "X": (31, wage(1400)), "C": (6, {})}, grant(2, 0), own={"M": 1}, parents={"C": ("M", None)}, apart_spm=["X"])
    for pays in (0, 100):
        yield fam(f"mother without pay, stepfather 1400 who pays {pays} of support, her child 8", "couple", {"M": (34, {}), "X": (36, wage(1400, child_support_expense=pays * 12)), "C": (8, {})},
                  grant(3, half(1400) - pays), True, {"M": 1}, {"C": ("M", None)})


def il_homes():
    # 50% of the 2026 poverty guideline for three is $13,660. At or below it the child qualifies, otherwise not (one secondary factor at most).
    law = lambda income: 8500 if income <= 13660 else 0
    w = lambda year, **more: dict(employment_income=year, **more)
    for word, married in (("married", True), ("unmarried", False)):
        for m, x in ((0, 0), (0, 16000), (10000, 10000), (4800, 9600)):
            yield fam(f"{word} parents, child 4; mother {m}, father {x} a year", "couple" if married else "partners", {"M": (34, w(m)), "X": (36, w(x)), "C": (4, {})}, law(m + x), married,
                      {"M": 1, "X": 1}, {"C": ("M", "X")}, dep=[k for k, v in (("M", m), ("X", x)) if v < 5000])
    three = dict(own={"M": 1, "X": 1}, parents={"C": ("M", None), "M": ("X", None)})
    for g, m in ((0, 0), (16000, 0), (0, 16000), (16000, 16000), (30000, 4800)):
        yield fam(f"grandmother 50, daughter 25, her child 4; grandmother {g}, daughter {m} a year", "elder", {"X": (50, w(g)), "M": (25, w(m)), "C": (4, {})}, law(m), dep=["M"] if m < 5000 else [], **three)
    for g, m in ((0, 16000), (16000, 16000)):
        for rich in (20000, 40000) if not g else ():
            yield fam(f"grandmother 48 without pay, daughter 23 at college full time, her child 3; daughter {rich} a year", "elder", {"X": (48, w(0)), "M": (23, w(rich, is_full_time_student=True)), "C": (3, {})}, law(rich), dep=["M"], **three)
        yield fam(f"grandmother 48, daughter 23 at college full time, her child 3; grandmother {g}, daughter {m} a year", "elder", {"X": (48, w(g)), "M": (23, w(m, is_full_time_student=True)), "C": (3, {})}, law(m), dep=["M"], **three)
    for m, x in ((0, 20000), (10000, 25000)):
        yield fam(f"mother 48 with {m}, her daughter 23 at college full time with {x} and her child 3", "siblings", {"M": (48, w(m)), "X": (23, w(x, is_full_time_student=True)), "C": (3, {})}, law(m),
                  own={"M": 2}, parents={"C": ("M", None), "X": ("M", None)}, dep=["X"])
    sis = dict(own={"M": 1}, parents={"C": ("M", None), "M": (None, None), "X": (None, None)})
    for m, s in ((0, 16000), (16000, 0)):
        yield fam(f"sisters 30 and 27, child 4 of the older; mother {m}, sister {s} a year", "sisters", {"M": (30, w(m)), "X": (27, w(s)), "C": (4, {})}, law(m), dep=["M"] if not m else ["X"], **sis)
    yield fam("parent 30 without pay and an unrelated roommate with 16000 a year, child 4", "room", {"M": (30, {}), "X": (31, w(16000)), "C": (4, {})}, law(0), own={"M": 1}, parents={"C": ("M", None)}, apart_spm=["X"])
    yield fam("mother without pay, stepfather 16000 a year, her child 4 (he counts as a guardian)", "couple", {"M": (34, {}), "X": (36, w(16000)), "C": (4, {})}, law(16000), True, {"M": 1}, {"C": ("M", None)})


def wccc_homes():
    # 81,900 a year is 70% of the state median income for three until September and 66% from October. The limit is 60%, and 85% with a parent in high school,
    # whose family pays no copay up to the age of 21. Care costs 9,000.
    w = 81900
    pupil = dict(is_in_k12_school=True)
    e = lambda year: dict(employment_income=year)
    for word, married in (("married", True), ("unmarried", False)):
        yield fam(f"{word} parents, mother 18 in high school, father 21 with {w} a year, child 1", "couple" if married else "partners", {"M": (18, pupil), "X": (21, e(w)), "C": (1, {})}, 9000, married,
                  {"M": 1, "X": 1}, {"C": ("M", "X")}, dep=["M"])
        yield fam(f"{word} parents, mother 20 with {w} a year, father 19 in high school, child 1", "couple" if married else "partners", {"M": (20, e(w)), "X": (19, pupil), "C": (1, {})}, 9000, married,
                  {"M": 1, "X": 1}, {"C": ("M", "X")}, dep=["X"])
    three = dict(own={"M": 1, "X": 1}, parents={"C": ("M", None), "M": ("X", None)}, dep=["M"])
    for age in (17, 18):
        yield fam(f"grandmother 42 with {w} a year, daughter {age} in high school, her child 1", "elder", {"X": (42, e(w)), "M": (age, pupil), "C": (1, {})}, 9000, **three)
    yield fam(f"mother 38 with {w} a year, her son 16 in high school, her child 2", "siblings", {"M": (38, e(w)), "X": (16, pupil), "C": (2, {})}, 0,
              own={"M": 2}, parents={"C": ("M", None), "X": ("M", None)}, dep=["X"])
    yield fam(f"sisters 26 with {w} a year and 18 in high school, child 2 of the older", "sisters", {"M": (26, e(w)), "X": (18, pupil), "C": (2, {})}, 0,
              own={"M": 1}, parents={"C": ("M", None), "M": (None, None), "X": (None, None)}, dep=["X"])
    yield fam(f"mother 18 in high school, stepfather 21 with {w} a year, her child 1", "couple", {"M": (18, pupil), "X": (21, e(w)), "C": (1, {})}, 9000, True, {"M": 1}, {"C": ("M", None)})


def ct_homes():
    half = lambda x: max(x, 0)
    def single(p, help_, shelter):
        help_ = 994 / 3 + 20 if help_ else 0
        s = round(half(994 - half(p + help_ - 20)), 2)
        pay = half(shelter + 197.35 - half(p + s - 562)) if s > 0 or p > 0 else 0
        return s, pay
    for p, rent in ((0, 1000), (600, 1000), (1000, 1000), (1100, 1000), (1700, 1000), (1000, 250)):
        for help_ in (False, True):
            facts = lambda pension: dict(taxable_pension_income=pension * 12, rent=rent * 12, ssi_receives_shelter_from_others_in_household=help_)
            word = f"pension {p}{', shelter help' if help_ else ''}{', rent 250 each' if rent == 250 else ''}"
            shelter = min(rent, 400)
            # A couple shares the SSI budget: 1491 less the pension and 517 for shelter help, after 20.
            s = round(half(745.5 - half(p + (517 if help_ else 0) - 20) / 2), 2)
            need, own = shelter + 198.55, half(p + s - 562)
            pays_x = own < need and (s > 0 or p > 0)
            # Without SSI or an own income, the applied income of the other one, who qualifies, is the income to supplement.
            pays_m = s > 0 or (pays_x and own > 0)
            law = 12 * (pays_x * (need - own) + pays_m * (need - half(s - 562)))
            yield fam(f"married couple of 70 and 70, one has a {word}", "couple", {"M": (70, facts(0)), "X": (71, facts(p))}, law, True) | {"ssi": {"M": s, "X": s}}
            (sm, lm), (sx, lx) = single(0, help_, shelter), single(p, help_, shelter)
            yield fam(f"unmarried couple of 70 and 71, one has a {word}", "partners", {"M": (70, facts(0)), "X": (71, facts(p))}, 12 * (lm + lx)) | {"ssi": {"M": sm, "X": sx}}


HOMES = {11529: ct_homes, 11624: wccc_homes, 11609: il_homes, 13192: ms_homes, 13248: dc_homes, 13211: wa_homes}


def returns(f):
    """The ways to put a true family on tax returns: (name, groups, dependents, how the places are entered)."""
    kids = [k for k in f["people"] if k in "CD"]
    everyone = [k for k in f["people"]]
    minors = [k for k in everyone if f["people"][k][0] < 18]
    if f["kind"] == "couple":
        for roles in ("none", "kids", "full"):
            yield "joint return", [everyone], kids, roles
            yield "two returns", [["M", *kids], ["X"]], kids, roles
        return
    if f["kind"] == "room":
        for roles in ("none", "kids", "full"):
            yield "two returns", [["M", *kids], ["X"]], kids, roles
        return
    if f["kind"] != "siblings":
        for roles in ("none", "kids"):
            yield "one return, nothing said about the other adult", [everyone], minors, roles
    for who in f["dep"]:
        for roles in ("dependents", "full"):
            yield f"one return, {who} is a dependent", [everyone], [*kids, who], roles
    if f["people"]["X"][0] < 18:
        return
    for roles in ("none", "kids", "full"):
        yield "two returns, children with M", [["M", *kids], ["X"]], kids, roles
        if f["kind"] != "siblings" and kids:
            yield "two returns, children with X", [["X", *kids], ["M"]], kids, roles


def entries(pr):
    """Every true way to enter every true family. Yields (family, entry)."""
    for f in HOMES[pr]():
        adults = [k for k in f["people"] if k not in "CD"]
        with_own = [k for k in adults if f["own"].get(k)]
        counts = [(), *[(k,) for k in with_own], *([tuple(with_own)] if len(with_own) > 1 else [])]
        kids = [k for k in f["parents"] if k in "CD"]
        ids = ["none"]
        if kids:
            ids += ["mother only", "both of the child"]
            if any(f["parents"][k][1] == "X" for k in kids):
                ids += ["father only"]
            if any(k in "MX" for k in f["parents"]):
                ids += ["everybody's"]
        related = ["not said", "entered"] if pr == 13192 and f["rel"] else ["not said"]
        ssi = ["not said", "entered"] if "ssi" in f else ["not said"]
        units = ["shared", "apart"] if f["married"] else ["apart"]
        for (name, groups, dependents, roles), c, i, r, s in itertools.product(returns(f), counts, ids, related, ssi):
            for m in [*units, *(["left out"] if roles == "none" and r == "not said" else [])]:
                yield f, dict(units=m, counts="+".join(c) or "none", ids=i, returns=name, roles=roles, related=r, ssi=s, _groups=groups, _dependents=dependents)


def signature(pr, f, e, filled):
    """Which variables somebody entered: a run knows only for everybody at once whether something was entered."""
    s = {"units": e["units"] == "left out"}
    if not filled:
        s["counts"], s["ids"], s["related"] = e["counts"] != "none", e["ids"] != "none", e["related"] == "entered"
    s["roles"], s["ssi"] = {"dependents": "kids"}.get(e["roles"], e["roles"]), e["ssi"] == "entered"
    return tuple(sorted(s.items()))


def situation(pr, homes, number=0):
    """One situation with many homes. homes: list of (family, entry)."""
    out = {k: {} for k in ("people", "households", "tax_units", "spm_units", "marital_units", "families")}
    v = lambda x: {Y: x}
    leave_units = homes[0][1]["units"] == "left out"
    for n, (f, e) in enumerate(homes, number):
        key = {k: f"p{n}{k}" for k in f["people"]}
        ids = {k: n * 10 + j + 1 for j, k in enumerate(f["people"])}
        for k, (age, facts) in f["people"].items():
            p = {"age": v(age)}
            for name in FACTS[pr]:
                p[name] = v(facts.get(name, False if name in FLAGS else 0))
            if pr == 11624 and k in "CD":
                p["wa_wccc_provider_type"] = v("CENTER")
            if k in e["counts"].split("+"):
                p["own_children_in_household"] = v(f["own"][k])
            if e["ids"] != "none":
                p["person_id"] = v(ids[k])
                parents = f["parents"].get(k, ())
                use = [*parents]
                if e["ids"] == "mother only":
                    use = [a if a == "M" else "" for a in parents]
                if e["ids"] == "father only":
                    use = [a if a == "X" else "" for a in parents]
                if k in "MX" and e["ids"] != "everybody's":
                    use = []
                for slot, a in enumerate(use):
                    if a != "":
                        # A parent who lives elsewhere has a number that nobody here has. Brothers and sisters share it.
                        elsewhere = 100_000_000 + n * 10 + slot + (5 if k in "CD" else 0)
                        p[f"parent_{slot + 1}_id"] = v(ids[a] if a else elsewhere)
            if e["roles"] != "none":
                p["is_tax_unit_dependent"] = v(k in e["_dependents"])
            if e["roles"] == "full":
                filers = [x for g in e["_groups"] if k in g for x in g if x not in e["_dependents"]]
                head = max(filers, key=lambda x: f["people"][x][0])
                p["is_tax_unit_head"], p["is_tax_unit_spouse"] = v(k == head), v(k in filers and k != head)
            if e["related"] == "entered":
                p["is_related_to_head_or_spouse"] = v(f["rel"].get(k, True))
            if e["ssi"] == "entered":
                p["ssi"] = v(f["ssi"][k] * 12)
            out["people"][key[k]] = p
        members = [key[k] for k in f["people"]]
        state = {"members": members, "state_code": v(PR[pr][1])}
        if pr == 11624:
            state["county_str"] = v("KING_COUNTY_WA")
        out["households"][f"h{n}"] = state
        for j, g in enumerate(e["_groups"]):
            out["tax_units"][f"t{n}_{j}"] = {"members": [key[k] for k in g]}
        for j, g in enumerate([[k for k in f["people"] if k not in f["apart_spm"]], *[[k] for k in f["apart_spm"]]]):
            unit = {"members": [key[k] for k in g]}
            if pr == 11624 and not j:
                unit["spm_unit_pre_subsidy_childcare_expenses"] = v(9000)
            if pr == 11609:
                unit["takes_up_tanf_if_eligible"] = v(False)
            out["spm_units"][f"s{n}_{j}"] = unit
            out["families"][f"f{n}_{j}"] = {"members": unit["members"]}
        if not leave_units:
            couple = ["M", "X"] if e["units"] == "shared" else []
            for j, g in enumerate(([couple] if couple else []) + [[k] for k in f["people"] if k not in couple]):
                out["marital_units"][f"m{n}_{j}"] = {"members": [key[k] for k in g]}
    if leave_units:
        del out["marital_units"]
    return out


if __name__ == "__main__":
    import collections, sys
    for pr in PR:
        rows = list(entries(pr))
        print(pr, "families", len({f["label"] for f, _ in rows}), "entries", len(rows), "pools blank", len({signature(pr, f, e, False) for f, e in rows}), "filled", len({signature(pr, f, e, True) for f, e in rows}))
        seen = {}
        for f, e in rows:
            seen.setdefault(f["label"], round(f["law"], 2))
        if len(sys.argv) > 1:
            for k, x in seen.items():
                print("   ", x, "|", k)
        s = situation(pr, rows[:3])
        assert len(s["households"]) == 3
