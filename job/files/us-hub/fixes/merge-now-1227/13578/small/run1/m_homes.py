"""Made-up homes for policyengine-us#13578: ordinary ones first, then homes in which two returns each list one spouse of a married couple. Money in whole dollars."""
import random
STATES = "OH CA TX NY PA GA MT NC".split()
YEARS = (2025, 2026)


def person(age, unit, role, wages=0, interest=0, parents=(), spouse=None, student=False):
    return dict(age=age, unit=unit, role=role, wages=wages, interest=interest, parents=tuple(parents), spouse=spouse, student=student)


def ordinary(r, n):
    k = ("single", "one parent", "married parents", "unmarried parents", "three generations", "adult child", "student child", "older couple")[n % 8]
    pay = lambda: r.choice([0, 0, r.randint(26000, 90000), r.randint(26000, 60000)])
    kid = lambda u, ps: person(r.randint(0, 17), u, "DEPENDENT", parents=ps)
    if k == "single":
        p = [person(r.randint(20, 63), 0, "HEAD", pay())]
    elif k == "one parent":
        p = [person(r.randint(24, 50), 0, "HEAD", pay())] + [kid(0, [0]) for _ in range(r.randint(1, 3))]
    elif k == "married parents":
        p = [person(r.randint(26, 50), 0, "HEAD", r.randint(38000, 90000), spouse=1), person(r.randint(26, 50), 0, "SPOUSE", r.choice([0, 12000, 30000]), spouse=0)] + [kid(0, [0, 1]) for _ in range(r.randint(1, 3))]
    elif k == "unmarried parents":
        p = [person(r.randint(24, 50), 0, "HEAD", r.randint(26000, 60000)), person(r.randint(24, 50), 1, "HEAD", pay())] + [kid(0, [0, 1]) for _ in range(r.randint(1, 2))]
    elif k == "three generations":
        p = [person(r.randint(50, 62), 0, "HEAD", pay()), person(r.randint(24, 28), 1, "HEAD", pay(), parents=[0]), kid(1, [1])]
    elif k == "adult child":
        p = [person(r.randint(42, 60), 0, "HEAD", r.randint(26000, 90000)), person(r.choice([19, 20, 22]), 0, "DEPENDENT", r.choice([0, 0, 3000]), parents=[0])]
    elif k == "student child":
        p = [person(r.randint(42, 60), 0, "HEAD", r.randint(26000, 90000)), person(r.choice([19, 20, 22]), 0, "DEPENDENT", r.choice([0, 3500, 8000]), parents=[0], student=True)]
    else:
        p = [person(r.randint(50, 63), 0, "HEAD", r.randint(38000, 70000), spouse=1), person(r.randint(50, 63), 0, "SPOUSE", spouse=0)]
    return k, p, None


KINDS = ("both file", "first claimant doesn't file", "first claimant doesn't file", "second claimant doesn't file", "nobody files", "aunt files", "aunt doesn't file", "both parents of the first", "both parents of the first, one doesn't file", "sibling, first claimant doesn't file", "both file", "told Medicaid they will file")


def couple(r, n):
    """0 claims A = 1, and 3 claims B = 2; A and B are married."""
    k = KINDS[n % len(KINDS)]
    a_age, b_age = r.choice([17, 18, 19, 20, 20, 22]), r.choice([17, 18, 19, 20, 20, 22])
    low = lambda age: r.choice([0, 0, r.randint(500, 9000), r.randint(3000, 12000) if age < 19 else r.randint(500, 5000)])
    a, b = low(a_age), low(b_age)
    pay = lambda: r.randint(26000, 60000)
    entered = n % 3 == 2   # these homes enter who files, with small wages of the claimant who doesn't
    none = lambda: r.randint(3000, 11000) if entered else 0
    x, y = pay(), pay(); files = [True, True]
    if "first claimant doesn't" in k or k == "told Medicaid they will file":
        x, files[0] = none(), False
    if k in ("second claimant doesn't file", "aunt doesn't file", "both parents of the first, one doesn't file"):
        y, files[1] = none(), False
    if k == "nobody files":
        x, y, files = none(), none(), [False, False]
    ap, bp = [0], [3]
    if "aunt" in k:
        bp = []
    if "both parents of the first" in k:
        ap, bp = [0, 3], []
    i = r.choice([0, 0, 300, 1500])
    p = [person(r.randint(38, 55), 0, "HEAD", x), person(a_age, 0, "DEPENDENT", a, parents=ap, spouse=2), person(b_age, 1, "DEPENDENT", b, i, parents=bp, spouse=1), person(r.randint(38, 55), 1, "HEAD", y)]
    if "sibling" in k:
        p.append(person(r.choice([8, 15, 18, 20]), 0, "DEPENDENT", parents=[0]))
    says = [False, False]
    if k == "told Medicaid they will file":
        says[0] = True
    return k, p, dict(files=files, entered=entered, says=says)


def all_homes():
    r, out = random.Random(1357828), []
    for n in range(320):
        k, p, f = ordinary(r, n)
        for year in YEARS:
            out.append(dict(id=len(out), home=n, year=year, state=STATES[n % 8], kind="ordinary: " + k, group="ordinary", way=("counts", "ids", "none")[n % 3], people=p, f=f))
    for n in range(360):
        k, p, f = couple(r, n)
        st = r.choice(STATES)
        for year in YEARS:
            for way in ("ids", "first only", "counts", "none"):
                out.append(dict(id=len(out), home=1000 + n, year=year, state=st, kind=k, group="couple", way=way, people=p, f=f))
    return out
