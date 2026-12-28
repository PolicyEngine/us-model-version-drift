"""Run 1's homes plus the homes that its pools left out. X = the other adult, G = the grandmother."""
import homes_run1 as R
from homes_run1 import *

old_returns, old_wccc, old_il = R.returns, R.HOMES[11624], R.HOMES[11609]


def returns(f):
    everyone, kids = [*f["people"]], [k for k in f["people"] if k in "CD"]
    if f["kind"] == "inlaws":
        for roles in ("dependents", "full"):
            yield "one return, the young couple are dependents", [everyone], [*kids, "M", "X"], roles
        for roles in ("none", "kids", "full"):
            yield "two returns, the couple files jointly", [["M", "X", *kids], ["G"]], kids, roles
        return
    if f["kind"] == "son19":
        yield "one return, nothing said about the son", [everyone], kids, "none"
        for roles in ("dependents", "full"):
            yield "one return, the son is a dependent", [everyone], [*kids, "X"], roles
        for roles in ("none", "kids", "full"):
            yield "two returns, children with M", [["M", *kids], ["X"]], kids, roles
        return
    yield from old_returns(f)


R.returns = returns


def wccc_homes():
    yield from old_wccc()
    w, pupil = 81900, dict(is_in_k12_school=True)
    e = dict(employment_income=w)
    # The federal rule for this program counts a parent by marriage (45 CFR 98.2).
    yield fam(f"NEW mother 20 with {w} a year, her husband 19 in high school, her child 1 of another father", "couple", {"M": (20, e), "X": (19, pupil), "C": (1, {})}, 9000, True, {"M": 1}, {"C": ("M", None)})
    yield fam(f"NEW mother 38 with {w} a year, her son 19 in high school, her child 2", "son19", {"M": (38, e), "X": (19, pupil), "C": (2, {})}, 0, own={"M": 2}, parents={"C": ("M", None), "X": ("M", None)})
    yield fam(f"NEW sisters 26 with {w} a year and 19 in high school, child 2 of the older", "sisters", {"M": (26, e), "X": (19, pupil), "C": (2, {})}, 0, own={"M": 1},
              parents={"C": ("M", None), "M": (None, None), "X": (None, None)}, dep=["X"])


def il_homes():
    yield from old_il()
    # Family of three: 50% of the poverty guideline is 13,660. The couple has 17,500. For the four at home it is 16,500.
    people = {"G": (45, dict(employment_income=11000)), "M": (21, dict(employment_income=5000)), "X": (21, dict(employment_income=12500, is_full_time_student=True)), "C": (3, {})}
    yield fam("NEW grandmother 45 with 11000, son 21 at college full time with 12500, his wife 21 with 5000, their child 3", "inlaws", people, 0, True, {"M": 1, "X": 1, "G": 1}, {"C": ("M", "X"), "X": ("G", None)})
    yield fam("NEW grandmother 45 with 11000, son 21 at college full time with 12500, his wife 21 with 5000, her child 3 of another father", "inlaws", people, 0, True, {"M": 1, "G": 1}, {"C": ("M", None), "X": ("G", None)})


def ct_homes():
    # The amount by law depends on whether Connecticut deems a parent's income to a blind child. -1 stands for: not worked out.
    for wage in (0, 5100, 5400, 9000):
        yield fam(f"NEW married parents, father {wage} a month, their blind child 10", "couple", {"M": (40, dict(rent=6000)), "X": (42, dict(rent=6000, employment_income=wage * 12)), "C": (10, dict(rent=6000, is_blind=True))}, -1, True,
                  {"M": 1, "X": 1}, {"C": ("M", "X")})


R.HOMES[11624], R.HOMES[11609], R.HOMES[11529] = wccc_homes, il_homes, ct_homes
R.FACTS[11529] = ("employment_income", "rent", "is_blind")
R.FLAGS.add("is_blind")
entries, situation, signature = R.entries, R.situation, R.signature

if __name__ == "__main__":
    import collections
    for pr in (11624, 11609, 11529):
        n = collections.Counter(f["label"][:90] for f, _ in entries(pr))
        print(pr, sum(n.values()), {k: v for k, v in n.items() if k.startswith("NEW")})
        assert situation(pr, [next(iter(entries(pr)))])
