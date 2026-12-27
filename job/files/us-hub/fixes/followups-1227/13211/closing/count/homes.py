"""The made-up homes of this count. random_homes(): the ordinary draw. student_homes(): the same draw, only families with somebody of 18 to 20 in secondary school.
part_time_homes(): families with a part-time student of 18 next to other children. In the first two groups every part-time student of 18 is entered as one."""
from sweep_homes_wa import DrawWa, draw
from b_homes import part_time

def random_homes(count=6000, seed=20261327):
    return [dict(h, n=f"r{h['n']}", part="sweep", group="random families") for h in draw(count, seed)]

def student_homes(count=2500, seed=20261328):
    d = DrawWa(seed); out = []; n = 0
    while len(out) < count:
        h = d.home(f"s{n}"); n += 1
        if any(q.get("student") and 18 <= q["age"] <= 20 for q in h["people"]): out.append(dict(h, part="sweep", group="families with a student of 18 to 20"))
    return out, n

def part_time_homes(count=2500, seed=20261329):
    return [dict(h, n="t" + h["n"], part="part", group={"part time, entered": "part-time student of 18, entered", "part time, not entered": "part-time student of 18, not entered"}[h["group"]]) for h in part_time(count, seed)]
