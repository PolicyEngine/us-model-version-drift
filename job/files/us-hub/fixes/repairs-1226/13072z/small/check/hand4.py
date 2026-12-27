"""Single households, each run on its own. want = by law, by hand, for the family in the name."""
def a(n, s='-', e=0, h=0, u=0, z=0, tu=None, mu=None): return dict(k='a', n=n, s=s, e=e, h=h, u=u, z=z, tu=tu or n, mu=mu or n)
def c(n, age, ids=(0, 0), par='p', tu=None): return dict(k='c', n=n, age=age, ids=list(ids), par=list(par), tu=tu or par[0])
L = []
def add(name, st, want, *M, mo='2025-06'): L.append(dict(name=name, st=st, want=want, M=list(M), mo=mo))
# 1,950 x 0.8 - 217 = 1,343, x 0.3 = 402.9 -> 403; 975 - 403 = 572 for four; 768 - 407 = 361 for three
p, q = a('p', e=1950, h=30), a('q', 'FT'); three = c('c', 3, ('p', 'x'))
eight = lambda *ids: c('d', 8, ids, 'q')
add('GA21 working mother with a child of 3 (both ids), full-time single student with a child of 8 without ids', 'GA', 572, p, three, q, eight(0, 0))
add('GA22 the same, the child of 8 with one id', 'GA', 572, p, three, q, eight('q', 0))
add('GA23 the same, the child of 8 with both ids', 'GA', 572, p, three, q, eight('q', 'x'))
add('GA24 as GA21, the student part-time: no exemption', 'GA', 361, p, three, a('q', 'PT'), eight(0, 0))
add('GA25 as GA21, the student has no child: no exemption (536 - 129 and so on: two people, 129)', 'GA', 129, p, three, q)
two = lambda *ids: c('d', 2, ids, 'q')
e = a('p', 'PT', e=1950, h=15); o = a('q', 'PT')
for st in ('IN', 'MO', 'GA'):
    add(f'{st}1 part-time single parent without a job (first) and a child of 2 without ids, part-time single parent with 1,950 and a child of 3 with both ids', st, 768, o, two(0, 0), e, three)
    add(f'{st}2 the same, listed the other way round', st, 768, e, three, o, two(0, 0))
    add(f'{st}3 as {st}1, the child of 2 with both ids', st, 768, o, two('q', 'x'), e, three)
# Kansas, three part-time single parents, children of 2 (no ids), 1 (no ids), 3 (ids): two claims are open for ... three children, so all three claim
add('KS7 two part-time students, one child without ids and one with: both claim', 'KS', 572, o, two(0, 0), e, three)
add('GA26 working mother (1,950), child of 3 without ids, the student father last', 'GA', 361, p, c('c', 3, par='pq'), q)
