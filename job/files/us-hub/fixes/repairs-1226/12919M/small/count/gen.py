"""My own New Mexico households for the second commit. Lawful amounts from my own law() below, apart from the model."""
import json, random
R = random.Random(41226); A = R.randint; N = 14
STD = {2023: (13850, 27700, 20800), 2024: (14600, 29200, 21900), 2025: (15750, 31500, 23625)}
DEP = {2023: (1250, 400), 2024: (1300, 450), 2025: (1350, 450)}
CTC = {2023: (600, 400, 200, 100, 75, 50, 25), 2024: (622, 414, 207, 103, 77, 51, 25), 2025: (637, 424, 212, 106, 79, 53, 26)}
# earned amount, credit, phase-out start (other / joint), rate; investment limit
E0 = {2023: (7840, 600, 9800, 16370), 2024: (8260, 632, 10330, 17250), 2025: (8490, 649, 10620, 17730)}
E1 = {2023: (11750, 3995, 21560, 28120), 2024: (12390, 4213, 22720, 29640), 2025: (12730, 4328, 23350, 30470)}
E2 = {2023: (16510, 6604, 21560, 28120), 2024: (17400, 6960, 22720, 29640), 2025: (17880, 7152, 23350, 30470)}
INV = {2023: 11000, 2024: 11600, 2025: 11950}
OLD = {'j': (8000, 16000, 24000, 315000), 's': (5500, 11000, 16000, 210000), 'm': (4000, 8000, 12000, 157500)}; OR = (.017, .032, .047, .049, .059)
NEW = {'j': (8000, 25000, 50000, 100000, 315000), 's': (5500, 16500, 33500, 66500, 210000), 'm': (4000, 12500, 25000, 50000, 157500)}; NR = (.015, .032, .043, .047, .049, .059)
def tax(x, k, y):
    b, r = ((OLD[k], OR) if y < 2025 else (NEW[k], NR)); t = lo = 0
    for hi, q in zip(b + (1e15,), r):
        t += max(0, min(x, hi) - lo) * q; lo = hi
    return t
def ctc(a, y):
    for l, v in zip((25000, 50000, 75000, 100000, 200000, 350000), CTC[y]):
        if a <= l: return v
    return CTC[y][6]
def gains(f, y):
    g = max(0, sum(p['lt'] for p in f) + min(0, sum(p['st'] for p in f)))
    return max(min(g, 1000 if y < 2025 else 2500), .4 * g if y < 2025 else 0)
def agi_of(f, cap): return sum(p['w'] for p in f) + max(-cap, sum(p['lt'] + p['st'] for p in f))
def law(returns, y):
    every = [p for _, f, _ in returns for p in f]; kids = sum(len(d) for _, _, d in returns); out = []
    for st, f, d in returns:
        sep = st == 'SEPARATE'; k = {'SINGLE': 's', 'SEPARATE': 'm'}.get(st, 'j'); a = agi_of(f, 1500 if sep else 3000); cl = any(p['cl'] for p in f)
        std = STD[y][{'SINGLE': 0, 'SEPARATE': 0, 'JOINT': 1, 'HEAD_OF_HOUSEHOLD': 2}[st]]
        if cl: std = min(std, max(DEP[y][0], DEP[y][1] + f[0]['w']))
        D = gains(every, y) / 2 if sep else gains(f, y)
        dd = 0 if cl else len(d)
        C = 4000 * max(0, dd - 1) if st in ('JOINT', 'HEAD_OF_HOUSEHOLD') else 0
        lo, hi = {'SINGLE': (15000, 35000), 'SEPARATE': (15000, 35000), 'JOINT': (30000, 70000), 'HEAD_OF_HOUSEHOLD': (20000, 50000)}[st]
        M = (.25 if a <= lo else .15 if a <= hi else .1) * sum(p['prem'] for p in f) if y < 2025 else 0
        top, s0, q0 = {'SINGLE': (36667, 20000, .15), 'SEPARATE': (27500, 15000, .2)}.get(st, (55000, 30000, .1))
        X = (0 if cl else len(f) + dd) * (2500 - q0 * max(0, a - s0)) if a <= top else 0
        pre = tax(max(0, a - std - D - C - M - X), k, y)
        if cl: child = work = 0
        elif sep: child, work = ctc(agi_of(every, 3000), y) * kids / 2, 0
        else:
            child = ctc(a, y) * len(d); e, m, s1, s2 = (E0, E1, E2)[min(2, len(d))][y]; r0, r1 = ((.0765, .0765), (.34, .1598), (.4, .2106))[min(2, len(d))]
            w = sum(p['w'] for p in f); work = 0
            if max(0, sum(p['lt'] + p['st'] for p in f)) <= INV[y] and (d or any(p['age'] >= 18 for p in f)):
                work = .25 * max(0, min(m, w * m / e) - r1 * max(0, max(a, w) - (s2 if st == 'JOINT' else s1)))
        out.append(dict(D=D, F=pre - child - work, C=child, M=M, a=a, cl=cl))
    return out
def P(age, w=(0,), g=(0,), prem=(0,), **k):
    return {**dict(age=age, w=R.choice(w), lt=R.choice(g), st=0, prem=R.choice(prem), cl=0, no=0, dis=0, rel=1), **k}
W = (0, 12000, 24000, 30000, 36000, 41000, 47000, 53000, 58000, 64000, 72000, 85000, 125000); LOW = (0, 3000, 6000, 12000, 14000, 20000); G = (0, 0, 500, 1000, 2000, 6000, 12000, 21000, -1000); PR = (0, 1200, 3000, 6000)
kid = lambda **k: P(A(0, 3), **k)
KINDS = {
 'Separate returns, spouse of 17 claimed by another return, child on the older return': lambda: [('SEPARATE', [P(A(18, 24), W, G)], [kid() for _ in range(A(1, 2))]), ('SEPARATE', [P(17, LOW, G[:-1], cl=1)], [])],
 'Separate returns, spouse of 17 claimed by another return, no child': lambda: [('SEPARATE', [P(A(18, 24), W, G)], []), ('SEPARATE', [P(17, LOW, G[:-1], cl=1)], [])],
 'Separate returns of 17 and 16, one child': lambda: [('SEPARATE', [P(17, W, G[:-1])], [kid()]), ('SEPARATE', [P(16, W, G[:-1])], [])],
 'Claimed minor alone who works': lambda: [('SINGLE', [P(17, (12000, 14150, 15000, 16000, 18000, 24000, 33000, 48000), (1000, 2000, 4000, 6000, 12000, 21000, 40000), cl=1)], [])],
 'Claimed minor alone who works, no Social Security number': lambda: [('SINGLE', [P(17, (12000, 14150, 15000, 16000, 18000, 24000, 33000, 48000), (1000, 2000, 4000, 6000, 12000, 21000, 40000), cl=1, no=1)], [])],
 'Adult, spouse of 17 and children, joint, nobody has a Social Security number': lambda: [('JOINT', [P(A(18, 24), W, G, no=1), P(17, LOW, G[:-1], no=1)], [kid(no=1) for _ in range(A(1, 2))])],
 'Parent under 18 and children, nobody has a Social Security number': lambda: [('HEAD_OF_HOUSEHOLD', [P(A(16, 17), W, G[:-1], no=1)], [kid(no=1) for _ in range(A(1, 2))])],
 'Adult and spouse of 17, joint, no Social Security numbers, no child': lambda: [('JOINT', [P(A(18, 24), W, G, no=1), P(17, LOW, G[:-1], no=1)], [])],
 'Two parents of 40 to 50 and children of 17 and 15, joint': lambda: [('JOINT', [P(A(40, 50), W, G, PR), P(A(40, 50), W, G, PR)], [P(17, g=G[:-1]), P(15)])],
 'Adult and spouse of 17, joint, both pay premiums': lambda: [('JOINT', [P(A(18, 24), W, G, PR), P(17, LOW, G[:-1], PR)], [kid() for _ in range(A(0, 1))])],
 'Spouses of 17 and 16 and child, joint, both pay premiums': lambda: [('JOINT', [P(17, W, G[:-1], PR), P(16, LOW, G[:-1], PR)], [kid()])],
 'Adult and spouse of 17, separate returns, both pay premiums, one or no child': lambda: [('SEPARATE', [P(A(18, 24), W, G, PR)], [kid() for _ in range(A(0, 1))]), ('SEPARATE', [P(17, W, G[:-1], PR)], [])],
}
V = dict(D='nm_net_capital_gains_deduction', F='nm_income_tax', C='nm_ctc', L='nm_low_income_comprehensive_tax_rebate', M='nm_medical_care_expense_deduction')
def person_line(p):
    e = [f"age: {p['age']}"] + [f'{v}: {p[q]}' for v, q in (('employment_income', 'w'), ('long_term_capital_gains', 'lt'), ('medical_expense_health_insurance_premiums', 'prem')) if p[q]]
    e += ['claimed_as_dependent_on_another_return: true'] * p['cl'] + ['ssn_card_type: NONE'] * p['no'] + ['is_permanently_and_totally_disabled: true'] * p['dis'] + ['is_related_to_head_or_spouse: false'] * (1 - p['rel'])
    return '{' + ', '.join(e) + '}'
def block(hs):
    PP, T, U, H = [], [], [], []
    for h, rs in enumerate(hs):
        names, mar = [], []
        for t, (st, f, d) in enumerate(rs):
            mine = []
            for i, p in enumerate(f + d):
                n = f'p{h}{"ab"[t]}{i}'; mine.append(n); names.append(n); PP.append(f'      {n}: {person_line(p)}')
                if i < len(f): mar.append(n)
                else: U.append(f'      u{n}: {{members: [{n}]}}')
            T.append(f"      t{h}{'ab'[t]}: {{members: [{', '.join(mine)}], filing_status: {st}, adjusted_gross_income: {agi_of(f, 1500 if st == 'SEPARATE' else 3000)}}}")
        U.append(f"      u{h}: {{members: [{', '.join(mar)}]}}"); H.append(f"      h{h}: {{members: [{', '.join(names)}], state_code: NM}}")
    return ['  input:', '    people:'] + PP + ['    tax_units:'] + T + ['    marital_units:'] + U + ['    households:'] + H
if __name__ == '__main__':
    lines, key = [], {}
    for y in (2023, 2024, 2025):
        for rep in range(2):
            hs, idx = [], []
            for kind, make in KINDS.items():
                for _ in range(N): rs = make(); hs.append(rs); idx.append((kind, rs))
            L = [x for rs in hs for x in law(rs, y)]
            for q, v in V.items():
                want = [-1 if q == 'L' else round(x[q], 4) for x in L]; nm = f'MINE{y}{rep}{q}'
                lines += [f'- name: {nm}', f'  period: {y}', '  absolute_error_margin: 0.06'] + block(hs) + ['  output:', f"    {v}: [{', '.join(map(str, want))}]", '']
                key[nm] = dict(year=y, want=want, idx=idx, cl=[int(x['cl']) for x in L])
    open('mine.yaml', 'w').write('\n'.join(lines)); json.dump(key, open('mine_key.json', 'w')); print(len(key), 'cases', sum(len(k['idx']) for n, k in key.items() if n.endswith('D')), 'households')
