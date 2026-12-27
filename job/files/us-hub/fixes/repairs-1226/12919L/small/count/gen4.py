"""448 households of kinds that share the code: an adult of 65 or older with a spouse of 17, and adults entered as dependents. 2023 and 2024."""
import json, random
three = open('gen3.py').read(); exec(three[:three.index('\ndef law(')])
R = random.Random(41226); A = R.randint; N = 14
def law(returns, y):
    out = []
    for st, f, d in returns:
        other = sum(p['w'] for p in f) + max(-3000, sum(p['lt'] + p['st'] for p in f)); ss = taxable_ss(sum(p['ss'] for p in f), other, st); agi = other + ss
        k = 's' if st == 'SINGLE' else 'j'; old = lambda p: p['age'] > 64
        std = STD[y][{'SINGLE': 0, 'JOINT': 1, 'HEAD_OF_HOUSEHOLD': 2}[st]] + sum(p['blind'] + old(p) for p in f) * BLIND[y][st != 'JOINT']
        D = gains_deduction(f, 0, y); C = 4000 * max(0, len(d) - 1) if st != 'SINGLE' else 0
        E = sum(p['prem'] for p in f); fed = max(0, E - .075 * max(0, agi)); fed = fed if fed > std else 0
        M = step(agi, {'SINGLE': (15000, 35000), 'JOINT': (30000, 70000), 'HEAD_OF_HOUSEHOLD': (20000, 50000)}[st] + (1e12,), (.25, .15, .1)) * (E - fed)
        top, start, rate = (36667, 20000, .15) if st == 'SINGLE' else (55000, 30000, .1)
        X = (len(f) + len(d)) * (2500 - rate * max(0, agi - start)) if agi <= top else 0
        t0, w0 = (18000, 1500) if st == 'SINGLE' else (30000, 3000)
        B = sum(p['blind'] or old(p) for p in f) * (8000 if agi <= t0 else max(0, 8000 - 1000 * -int(-(agi - t0) // w0)))
        SS = ss if agi <= (100000 if st == 'SINGLE' else 150000) else 0
        pre = tax(max(0, agi - max(std, fed) - D - C - M - X - B - SS), OLD[k]); credit = step(agi, (25000, 50000, 75000, 100000, 200000, 350000, 1e12), CTC[y]) * len(d)
        tab, inv = EIC[y]; e, most, s1, s2, q = tab[min(len(d), 2)]; w = sum(p['w'] for p in f)
        if max(0, sum(p['lt'] + p['st'] for p in f)) <= inv and (d or any(18 <= p['age'] <= 64 for p in f)):
            credit += .25 * max(0, min(most, w * most / e) - q * max(0, max(agi, w) - (s2 if st == 'JOINT' else s1)))
        out.append((D, pre, pre - credit, agi))
    return out
def person(age, filer=True, odd=.35):
    p = dict(age=age, lt=R.choice([0, 0, 1, 1, 1, -1]) * R.choice([500, 1000, 2000, 5000, 12000, 21000, 60000]), st=R.choice([0, 0, 0, 0, 1, -1]) * R.choice([400, 2000, 7000]), w=0, blind=0, dis=0, prem=0, ss=0, nd=0)
    if filer:
        p['w'] = R.choice([0, 0, 12000, 24000, 33000, 41000, 48000, 53000, 58000, 64000, 72000, 85000, 125000])
        if R.random() < odd: p['prem'] = R.choice([800, 2400, 4500, 7000, 10000, 13000])
        if R.random() < odd / 2: p['ss'] = R.choice([4800, 12000, 24000])
        if R.random() < odd / 3: p['blind'] = 1
    if R.random() < (.25 if filer else .1): p['dis'] = 1
    return p
age = lambda: R.choice([A(20, 45), A(46, 64), A(65, 75)]); kid = lambda: person(A(0, 1), False)
KINDS = {
 'Adult of 65 to 75 and spouse of 17, joint': lambda: ([('JOINT', [person(A(65, 75)), person(17)], [])], 0),
 'Adult alone, entered as a dependent': lambda: ([('SINGLE', [person(age())], [])], 1),
 'Two adults, both entered as dependents, joint': lambda: ([('JOINT', [person(age()), person(age())], [])], 1),
 'Adult entered as a dependent, one or two children': lambda: ([('HEAD_OF_HOUSEHOLD', [person(age())], [kid() for _ in range(A(1, 2))])], 1),
}
body = three[three.index('M4 = ('):].replace('(2023, 2024, 2025)', '(2023, 2024)').replace('rs = make(); h += 1', 'rs, flag = make(); h += 1').replace("+ ['is_perm", "+ ['is_tax_unit_dependent: true'] * (flag and i < len(fs)) + ['is_perm").replace("MORE{n", "KIND{n").replace('more', 'kinds').replace("if p['age'] < 18]", "]")
exec(body)
