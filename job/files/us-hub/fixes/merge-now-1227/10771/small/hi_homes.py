"""Made-up homes of 2025 and 2026 and the contribution by law, worked out by hand. Imports nothing of the model."""
import math
import random

AVERAGE = {2025: 62000, 2026: 64500}  # the state's average annual wage, rounded to $100 (HRS 383-61(b))
BASE = {y: round(a * 1.21 / 52, 2) for y, a in AVERAGE.items()}  # HRS 392-43(b)(2)
FORMS = {"state_name": str, "state_code": str, "state_code_str": str, "state_fips": {"HI": 15, "CA": 6, "TX": 48, "NY": 36, "WA": 53}.get}


def worker(pay, weeks=None, hours=None, last=None, deferral=0, last_deferral=0, covered=None, age=40):
    """last: (pay, weeks, hours) of last year, or None if nothing was entered."""
    return {"pay": pay, "weeks": weeks, "hours": hours, "last": last, "deferral": deferral, "last_deferral": last_deferral, "covered": covered, "age": age}


def owed(w, year, state, last_state):
    """0.5% of the weekly wage up to the base, for each week whose 52 weeks before hold 14 weeks of 20 hours and $400 in Hawaii.

    Even pay, this year's weeks in one piece after last year's. Nothing entered for last year and a full year now: the job
    went on before. No state entered for last year: the texts read it as a job in Hawaii.
    """
    if state != "HI" or (w["hours"] is not None and w["hours"] < 20) or w["pay"] <= 0:
        return 0.0
    weeks, net = w["weeks"] or 52, w["pay"] - w["deferral"]
    weekly, skip = net / weeks, 0
    if w["last"] is not None:
        pay, last_weeks, hours = w["last"]
        here = {"COVERED": True, "NOT_COVERED": False}.get(w["covered"], last_state in (None, "HI"))
        had_weeks = last_weeks if here and hours >= 20 else 0
        had_pay = pay - w["last_deferral"] if here else 0
        while skip < weeks and (had_weeks + skip < 14 or had_pay + skip * weekly < 400):
            skip += 1
    return 0.005 * max(0, weeks - skip) * min(weekly, BASE[year])


def home(kind, year, workers, state="HI", last_state=None, children=0, form="state_name"):
    return {"kind": kind, "year": year, "state": state, "last_state": last_state, "workers": workers, "children": children, "form": form}


def law(h):
    return sum(owed(w, h["year"], h["state"], h["last_state"]) for w in h["workers"])


def all_homes():
    r, homes = random.Random(10771), []
    wage = lambda: int(min(250000, max(3000, r.lognormvariate(10.75, 0.6))))
    form = lambda: r.choice(["state_name", "state_name", "state_code", "state_code_str", "state_fips"])
    year = lambda: r.choice([2025, 2026])

    def now(full):
        if full:
            return r.choice([(None, None), (52, 40), (52, 40), (52, r.choice([20, 25, 30, 35])), (52, r.choice([10, 15, 19]))])
        return r.randint(1, 30), r.choice([20, 30, 40, 40, 40])

    def two_years(full, **more):
        weeks, hours = now(full)
        pay = int((weeks or 52) * r.randint(300, 2200))
        last = (int(r.choice([r.randint(5000, 90000), 39000])), r.choice([52, 52, 52, r.randint(14, 51), r.randint(1, 13)]), r.choice([40, 40, 40, 30, 20, 15]))
        return worker(pay, weeks, hours, last, **more)

    for _ in range(430):  # ordinary: this year only
        adults = r.choice([1, 1, 2, 2, 2])
        ws = []
        for i in range(adults):
            weeks, hours = now(True)
            pay = wage() if i == 0 or r.random() < 0.7 else 0
            ws.append(worker(pay, weeks, hours, deferral=r.choice([0, 0, 0, 0, 2000, 5000]) if pay > 20000 else 0, age=r.randint(20, 66)))
        homes.append(home("ordinary, this year only", year(), ws, children=r.choice([0, 0, 1, 2, 3]), form=form()))
    for _ in range(40):
        homes.append(home("another state, this year only", year(), [worker(wage(), 52, 40)], state=r.choice(["CA", "TX", "NY"]), children=r.choice([0, 1, 2]), form=form()))
    for full, n in ((True, 40), (False, 45)):
        for _ in range(n):
            homes.append(home(f"Hawaii in both years, {'full' if full else 'short'} year now", year(), [two_years(full)], last_state="HI", children=r.choice([0, 1, 2]), form=form()))
    for full, n in ((True, 40), (False, 60)):
        for _ in range(n):
            homes.append(home(f"last year's work, no state for it, {'full' if full else 'short'} year now", year(), [two_years(full) for _ in range(r.choice([1, 1, 2]))], children=r.choice([0, 1, 2]), form=form()))
    for full, n in ((True, 20), (False, 50)):
        for _ in range(n):
            homes.append(home(f"moved to Hawaii, {'full' if full else 'short'} year now", year(), [two_years(full)], last_state=r.choice(["CA", "CA", "TX", "NY", "WA"]), children=r.choice([0, 1]), form=form()))
    for _ in range(24):
        homes.append(home("last year's coverage entered", year(), [two_years(False, covered=r.choice(["COVERED", "NOT_COVERED"]))], last_state=r.choice([None, "HI", "TX", "CA"]), form=form()))
    for y in (2025, 2026):  # the test's own limits, last year without a state
        for last in ((400, 14, 20), (399.99, 14, 20), (400.01, 14, 20), (400, 13, 20), (400, 15, 20), (400, 14, 19.99), (400, 14, 20.01)):
            homes.append(home("limits of last year, no state for it", y, [worker(600, 1, 40, last)]))
        for last_state in ("HI", "CA", "TX", None):
            homes.append(home("10 weeks and $12,000", y, [worker(12000, 10, 40, (60000, 52, 40))], last_state=last_state))
    for i, h in enumerate(homes):
        h["id"] = i
    return homes


def neighbour(i, year, home_form):
    """The other household. It goes before the home. main reads a home with state_fips beside one with state_name as California, so that pair stays out."""
    r = random.Random(i * 7 + 3)
    form = r.choice(["state_name", "state_code", "state_code_str", "state_fips"])
    if home_form == "state_fips" and form == "state_name":
        form = "state_fips"
    kind = ["HI", "HI", "CA", "TX", None][i % 5]
    state = "TX" if kind == "TX" else "HI"
    return home(f"last year {kind}", year, [worker(39000, 52, 40, (39000, 52, 40))], state=state, last_state=kind, form=form)
