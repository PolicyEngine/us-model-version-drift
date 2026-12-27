"""My own made-up New Mexico households. The lawful amounts are worked out here from the statute and the IRS tables, apart from the model."""
import json, random
R = random.Random(20261226); A = R.randint; N = 20
STD = {2023: (13850, 27700, 20800), 2024: (14600, 29200, 21900), 2025: (15750, 31500, 23625)}   # single and separate, joint, head of household
BLIND = {2023: (1500, 1850), 2024: (1550, 1950), 2025: (1600, 2000)}                              # married, unmarried
CTC = {2023: (600, 400, 200, 100, 75, 50, 25), 2024: (622, 414, 207, 103, 77, 51, 25), 2025: (637, 424, 212, 106, 79, 53, 26)}
EIC = {2023: ({0: (7840, 600, 9800, 16370, .0765), 1: (11750, 3995, 21560, 28120, .1598), 2: (16510, 6604, 21560, 28120, .2106)}, 11000),
       2024: ({0: (8260, 632, 10330, 17250, .0765), 1: (12390, 4213, 22720, 29640, .1598), 2: (17400, 6960, 22720, 29640, .2106)}, 11600),
       2025: ({0: (8490, 649, 10620, 17730, .0765), 1: (12730, 4328, 23350, 30470, .1598), 2: (17880, 7152, 23350, 30470, .2106)}, 11950)}
OLD = dict(j=((0, .017), (8000, .032), (16000, .047), (24000, .049), (315000, .059)), s=((0, .017), (5500, .032), (11000, .047), (16000, .049), (210000, .059)), m=((0, .017), (4000, .032), (8000, .047), (12000, .049), (157500, .059)))
NEW = dict(j=((0, .015), (8000, .032), (25000, .043), (50000, .047), (100000, .049), (315000, .059)), s=((0, .015), (5500, .032), (16500, .043), (33500, .047), (66500, .049), (210000, .059)), m=((0, .015), (4000, .032), (12500, .043), (25000, .047), (50000, .049), (157500, .059)))
def tax(x, table):
    t = 0
    for i, (lo, r) in enumerate(table):
        hi = table[i + 1][0] if i + 1 < len(table) else 1e12
        if x > lo: t += (min(x, hi) - lo) * r
    return t
def step(a, limits, rates):
    for l, r in zip(limits, rates):
        if a <= l: return r
    return rates[-1]
def gains_deduction(filers, biz, y):
    long_ = sum(p['lt'] + max(0, p['nd']) for p in filers); short = sum(p['st'] for p in filers)
    g = max(0, long_ - max(0, -short))
    return max(min(g, 1000), .4 * g) if y < 2025 else max(min(g, 2500), .4 * min(1e6, max(0, min(biz, g))))
def law(returns, biz, y, given=None):
    out = []; every = [p for _, f, _ in returns for p in f]; kids_all = sum(len(d) for _, _, d in returns)
    joint_agi = lambda f, cap: sum(p['w'] for p in f) + max(-cap, sum(p['lt'] + p['st'] + max(0, p['nd']) for p in f))   # distributions net on Schedule D
    for num, (st, f, d) in enumerate(returns):
        sep = st == 'SEPARATE'; k = {'SINGLE': 's', 'SEPARATE': 'm'}.get(st, 'j')
        agi = given[num] if given else joint_agi(f, 1500 if sep else 3000)
        std = STD[y][{'SINGLE': 0, 'SEPARATE': 0, 'JOINT': 1, 'HEAD_OF_HOUSEHOLD': 2}[st]] + sum(p['blind'] for p in f) * BLIND[y][st in ('SINGLE', 'HEAD_OF_HOUSEHOLD')]
        D = gains_deduction(every, biz, y) / 2 if sep else gains_deduction(f, biz, y)
        C = 4000 * max(0, len(d) - 1) if st in ('JOINT', 'HEAD_OF_HOUSEHOLD') else 0
        lim = {'SINGLE': (15000, 35000), 'SEPARATE': (15000, 35000), 'JOINT': (30000, 70000), 'HEAD_OF_HOUSEHOLD': (20000, 50000)}[st]
        M = step(agi, lim + (1e12,), (.25, .15, .1)) * sum(p['prem'] for p in f) if y < 2025 else 0
        top, start, rate = {'SINGLE': (36667, 20000, .15), 'SEPARATE': (27500, 15000, .2)}.get(st, (55000, 30000, .1))
        X = (len(f) + len(d)) * (2500 - rate * max(0, agi - start)) if agi <= top else 0
        t0, w0 = {'SINGLE': (18000, 1500), 'SEPARATE': (15000, 1500)}.get(st, (30000, 3000))   # blind filers, PIT-ADJ table 1
        B = sum(p['blind'] for p in f) * (8000 if agi <= t0 else max(0, 8000 - 1000 * -int(-(agi - t0) // w0)))
        pre = tax(max(0, agi - std - D - C - M - X - B), (OLD if y < 2025 else NEW)[k])
        amount = lambda a: step(a, (25000, 50000, 75000, 100000, 200000, 350000, 1e12), CTC[y])
        if sep: credit = amount(joint_agi(every, 3000)) * kids_all / 2
        else:
            credit = amount(agi) * len(d)
            tab, inv = EIC[y]; e, most, s1, s2, q = tab[min(len(d), 2)]; w = sum(p['w'] for p in f)
            invest = max(0, sum(p['lt'] + p['st'] + max(0, p['nd']) for p in f))
            if invest <= inv and (d or any(18 <= p['age'] <= 64 for p in f)):
                credit += .25 * max(0, min(most, w * most / e) - q * max(0, max(agi, w) - (s2 if st == 'JOINT' else s1)))
        out.append((D, pre, pre - credit, agi))
    return out
def person(age, filer=True, w=True):
    p = dict(age=age, lt=R.choice([0, 0, 0, 1, 1, 1, 1, 1, 1, -1]) * R.choice([500, 1000, 2000, 3500, 5000, 8000, 12000, 21000, 60000]), st=R.choice([0, 0, 0, 0, 1, -1]) * R.choice([400, 2000, 7000]),
             nd=R.choice([0, 0, 0, 1]) * R.choice([300, 1500, 4000]), w=0, blind=0, dis=0, prem=0)
    if filer and w: p['w'] = R.choice([0, 9000, 21000, 30000, 38000, 44000, 50000, 56000, 62000, 70000, 80000, 120000])
    if filer and R.random() < .12: p['blind'] = 1
    if R.random() < .1: p['dis'] = 1
    if filer and R.random() < .3: p['prem'] = R.choice([1200, 3000, 6000, 9000, 12000])
    return p
f = person; kid = lambda: person(A(0, 1), False); some = lambda: R.random() < .4
KINDS = {
 'Under 18, files alone': lambda: [('SINGLE', [f(A(14, 17))], [])],
 'Parent under 18 and one or two children': lambda: [('HEAD_OF_HOUSEHOLD', [f(A(16, 17))], [kid() for _ in range(A(1, 2))])],
 'Both spouses under 18, joint': lambda: [('JOINT', [f(17), f(16, True, some())], [])],
 'Both spouses under 18 and child, joint': lambda: [('JOINT', [f(17), f(16, True, some())], [kid()])],
 'Adult and spouse under 18, joint': lambda: [('JOINT', [f(A(18, 24)), f(17, True, some())], [])],
 'Adult, spouse under 18 and one or two children, joint': lambda: [('JOINT', [f(A(18, 24)), f(17, True, some())], [kid() for _ in range(A(1, 2))])],
 'Adult and spouse under 18, separate returns': lambda: [('SEPARATE', [f(A(18, 24))], []), ('SEPARATE', [f(17)], [])],
 'Adult and spouse under 18, separate returns, child': lambda: [('SEPARATE', [f(A(18, 24))], [kid()]), ('SEPARATE', [f(17)], [])],
 'Parent whose spouse died, child of 14 to 17, joint': lambda: [('JOINT', [f(A(35, 60))], [person(A(14, 17), False)])],
 'Single parent and child of 14 to 17': lambda: [('HEAD_OF_HOUSEHOLD', [f(A(35, 60))], [person(A(14, 17), False)])],
 'Two parents and child of 14 to 17, joint': lambda: [('JOINT', [f(A(41, 60)), f(A(35, 40))], [person(A(14, 17), False)])],
 'Two adults, separate returns, child of 14 to 17': lambda: [('SEPARATE', [f(A(41, 60))], [person(A(14, 17), False)]), ('SEPARATE', [f(A(35, 40))], [])],
}
M4 = (('D', 'nm_net_capital_gains_deduction'), ('T', 'nm_income_tax_before_non_refundable_credits'), ('F', 'nm_income_tax'), ('L', 'nm_low_income_comprehensive_tax_rebate'))
lines, key, n = [], {}, 0
for y in (2023, 2024, 2025):
    for agi, mu in ((1, 1), (1, 1), (0, 1), (1, 0)):
        n += 1; P, T, U, H, want, idx = [], [], [], [], {q: [] for q, _ in M4}, []; h = 0
        for kind, make in KINDS.items():
            for _ in range(N):
                rs = make(); h += 1; biz = R.choice([0, 0, 0, 5000, 9000, 30000]) if y == 2025 else 0; names, mar, mem = [], [], []
                for t, (st, fs, ds) in enumerate(rs):
                    mine = []
                    for i, p in enumerate(fs + ds):
                        nm = f'p{h}{"ab"[t]}{i}'; mine.append(nm); names.append(nm)
                        e = [f"age: {p['age']}"] + [f'{v}: {p[q]}' for v, q in (('employment_income', 'w'), ('long_term_capital_gains', 'lt'), ('short_term_capital_gains', 'st'), ('non_sch_d_capital_gains', 'nd'), ('medical_expense_health_insurance_premiums', 'prem')) if p[q]]
                        e += ['is_blind: true'] * p['blind'] + ['is_permanently_and_totally_disabled: true'] * p['dis']
                        P.append(f"      {nm}: {{{', '.join(e)}}}")
                        if i < len(fs): mar.append(nm)
                        else: U.append(f'      u{nm}: {{members: [{nm}]}}')
                    mem.append(mine)
                U.append(f"      u{h}: {{members: [{', '.join(mar)}]}}")
                old = lambda f, cap: sum(p['w'] + max(0, p['nd']) for p in f) + max(-cap, sum(p['lt'] + p['st'] for p in f))
                L = law(rs, biz, y, [old(f_, 1500 if st == 'SEPARATE' else 3000) for st, f_, _ in rs] if agi else None)
                for t, ((st, _, _), x) in enumerate(zip(rs, L)):
                    T.append(f"      t{h}{'ab'[t]}: {{members: [{', '.join(mem[t])}], filing_status: {st}" + (f', adjusted_gross_income: {x[3]}' if agi else '') + (f', nm_business_sale_net_capital_gain: {biz}' if biz and t == 0 else '') + '}')
                    for q, v in zip('DTFL', (x[0], x[1], x[2], -1)): want[q].append(round(v, 4))
                H.append(f"      h{h}: {{members: [{', '.join(names)}], state_code: NM}}")
                young = [p for _, fs, _ in rs for p in fs if p['age'] < 18]
                idx.append((kind, len(rs), dict(prem=any(p['prem'] for p in young), blind=any(p['blind'] for p in young), dis=any(p['dis'] for _, a, b in rs for p in a + b))))
        for q, v in M4:
            nm = f'OWN{n:02d}{q}'
            lines += [f'- name: {nm}', f'  period: {y}', '  absolute_error_margin: 0.06', '  input:', '    people:'] + P + ['    tax_units:'] + T + (['    marital_units:'] + U if mu else []) + ['    households:'] + H + ['  output:', f"    {v}: [{', '.join(map(str, want[q]))}]", '']
            key[nm] = dict(year=y, agi=agi, mu=mu, want=want[q], idx=idx)
open('own2.yaml', 'w').write('\n'.join(lines)); json.dump(key, open('own_key2.json', 'w'))
print(len(key), 'cases', sum(len(k['idx']) for a, k in key.items() if a.endswith('D')), 'households')
