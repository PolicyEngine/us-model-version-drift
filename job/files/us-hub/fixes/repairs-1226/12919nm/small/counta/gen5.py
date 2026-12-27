"""Households whose oldest minor can be a dependent, claimed minors who work, and separate returns of 19 and 17 with a child. 2023 to 2025.
Lawful amounts from the tables of the earlier scripts, worked out here apart from the model."""
import json, random
three = open('gen3.py').read(); exec(three[:three.index('\nKINDS = {')])
R = random.Random(51226); A = R.randint; N = 14
DEPSTD = {2023: (1250, 400), 2024: (1300, 450), 2025: (1350, 450)}   # IRC 63(c)(5): Rev. Proc. 2022-38, 2023-34, 2024-40
def law(returns, y):
    out = []; every = [p for _, f, _ in returns for p in f]
    income = lambda f, cap: sum(p['w'] for p in f) + max(-cap, sum(p['lt'] + p['st'] for p in f))
    for st, f, d in returns:
        sep = st == 'SEPARATE'; k = {'SINGLE': 's', 'SEPARATE': 'm'}.get(st, 'j'); agi = income(f, 1500 if sep else 3000); claimed = any(p.get('claimed') for p in f)
        std = STD[y][{'SINGLE': 0, 'SEPARATE': 0, 'JOINT': 1, 'HEAD_OF_HOUSEHOLD': 2}[st]]
        if claimed: std = min(std, max(DEPSTD[y][0], DEPSTD[y][1] + f[0]['w'])); d = []
        D = gains_deduction(every, 0, y) / 2 if sep else gains_deduction(f, 0, y)
        C = 4000 * max(0, len(d) - 1) if st in ('JOINT', 'HEAD_OF_HOUSEHOLD') else 0
        top, start, rate = {'SINGLE': (36667, 20000, .15), 'SEPARATE': (27500, 15000, .2)}.get(st, (55000, 30000, .1))
        X = (0 if claimed else len(f) + len(d)) * (2500 - rate * max(0, agi - start)) if agi <= top else 0
        pre = tax(max(0, agi - std - D - C - X), (OLD if y < 2025 else NEW)[k])
        amount = lambda a: step(a, (25000, 50000, 75000, 100000, 200000, 350000, 1e12), CTC[y]); n = sum(p.get('qc', 1) for p in d)
        if sep: credit = amount(income(every, 3000)) * sum(len(x) for _, _, x in returns) / 2
        else:
            credit = amount(agi) * n; tab, inv = EIC[y]; e, most, s1, s2, q = tab[min(n, 2)]; w = f[0]['w']; invest = max(0, sum(p['lt'] + p['st'] for p in f))
            if invest <= inv and n and not claimed: credit += .25 * max(0, min(most, w * most / e) - q * max(0, max(agi, w) - s1))
        out.append((D, pre, pre - credit, agi))
    return out
def p5(age, wages, gains=(500, 1000, 2000, 5000, 12000, 21000, 60000), **more):
    return dict(age=age, lt=R.choice([0, 1, 1, 1, 1, -1 if wages else 1]) * R.choice(gains), st=R.choice([0, 0, 0, 1, -1 if wages else 0]) * R.choice([400, 2000]) * (wages is not None), w=R.choice(wages) if wages else 0, blind=0, dis=0, prem=0, ss=0, nd=0, **more)
W = [0, 12000, 24000, 41000, 58000, 64000, 72000, 85000, 125000]; dis = lambda p, c=1.: {**p, 'dis': int(R.random() < c)}; low = (400, 900, 2500, 4500)
def pair(on):
    kids = [p5(A(0, 2), None) for _ in range(A(1, 2))]; r = [('SEPARATE', [dis(p5(A(18, 24), W), .08)], kids if on == 0 else []), ('SEPARATE', [dis(p5(17, W), .15)], kids if on == 1 else [])]; return r
KINDS = {
 'Filer of 13 to 16, disabled sibling of 17': lambda: [('HEAD_OF_HOUSEHOLD', [p5(A(13, 16), W)], [dis(p5(17, None))])],
 'Filer of 13 to 16, unrelated dependent of 17, low income': lambda: [('SINGLE', [p5(A(13, 16), W)], [p5(17, None, low, qc=0)])],
 'Filer of 17, sibling of 10 to 16': lambda: [('HEAD_OF_HOUSEHOLD', [dis(p5(17, W), .2)], [p5(A(10, 16), None, low)])],
 'Claimed by another return, works, files alone': lambda: [('SINGLE', [dis(p5(A(15, 17), [6000, 12000, 14149, 14150, 15000, 15300, 24000, 33000, 48000, 72000], claimed=1), .1)], [])],
 'Claimed by another return, works, has a baby': lambda: [('SINGLE', [p5(17, W, claimed=1)], [p5(1, None)])],
 'Separate returns of 18 to 24 and 17, child on the older return': lambda: pair(0),
 'Separate returns of 18 to 24 and 17, child on the younger return': lambda: pair(1),
}
body = three[three.index('M4 = ('):].replace("MORE{n", "SIB{n").replace('more', 'sib').replace("+ ['is_perm", "+ ['claimed_as_dependent_on_another_return: true'] * p.get('claimed', 0) + ['is_related_to_head_or_spouse: false'] * (p.get('qc') == 0) + ['is_perm")
exec(body)
