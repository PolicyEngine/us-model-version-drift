"""This round's own homes, with the rules of rd_homes_b: a parent without a child of their own on the return who reports one child beside minors with one id each, and single homes."""
import random
import rd_homes_b as H

R = random.Random(12271213); pick = lambda *a: R.choice(a); chance = lambda x: R.random() < x
p, hand, alone = H.p, H.hand, H.alone


def without_child():
    n = pick(1, 2, 2, 3); h = H.Home(f"a parent without another child reports one beside {n} with one id each"); a = R.randint(35, 52)
    M = h.add("m", a, wages=pick(0, 0, 0, 400, 641.25), assets=pick(0, 0, 0, 500, 1500)); truths = []
    if chance(.3): h.add("u", R.randint(20, 60), wages=pick(0, 0, 900, 2000), assets=pick(0, 0, 1000, 2900)); h.kind.append("somebody grown")
    for q in range(n):
        truth = "hers" if q == 0 else pick("in care", "nobody's")
        s = h.add(f"s{q}", R.randint(12, min(17, a - 14)), parents=[M] if q == 0 else [], care=[M] if truth == "in care" else [], support=pick(0, 0, 0, 0, 2400, 7200), assets=pick(0, 0, 0, 500, 1400, 2000, 2900, 3000.01)); far = h.elsewhere(); h.P[s]["id1"] = far; truths.append(truth)
    h.P[M]["own"] = 1; h.kind.append(" + ".join(sorted(truths))); return h.end()


def homes(): return [without_child() for _ in range(400)]


HAND = [
    hand("father 45 reports one, boys 17 and 16 alone with one id each elsewhere, one is his", [p(45, own=1), p(17, id1=91), p(16, id1=92)], [[0], [1], [2]], dict(t1="162", s1="766")),
    hand("the same, the elder one's id names him", [p(45, own=1), p(17, id1=1), p(16, id1=92)], [[0], [1], [2]], dict(t1="162", s1="766")),
    hand("the same with one boy", [p(45, own=1), p(17, id1=91)], [[0], [1]], dict(t1="162", s1="535")),
    hand("mother 40 reports three and has 1500, child 11, boys 17 and 16 with one id each, both hers, 1500.00", [p(40, own=3, assets=1500), p(11, id1=1), p(17, id1=91), p(16, id1=92, assets=1500)], alone(4), dict(t1="247", s1="961")),
    hand("the same with 1500.01", [p(40, own=3, assets=1500), p(11, id1=1), p(17, id1=91), p(16, id1=92, assets=1500.01)], alone(4), dict(t1="0", s1="0")),
    hand("mother 40, child 8, three boys alone with 2900 each", [p(40), p(8, id1=1), p(17, assets=2900), p(16, assets=2900), p(15, assets=2900)], alone(5), dict(t1="162", s1="0")),
    hand("mother 40, child 8, six alone with 500 each", [p(40), p(8, id1=1), *(p(17 - i, assets=500) for i in range(6))], alone(8), dict(t1="162", s1="0")),
]
