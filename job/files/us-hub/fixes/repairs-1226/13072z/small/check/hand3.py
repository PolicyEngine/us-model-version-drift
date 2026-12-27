"""Single households, each run on its own. want = the lawful amount by hand."""
def a(n, s='-', e=0, h=0, u=0, z=0, tu=None, mu=None): return dict(k='a', n=n, s=s, e=e, h=h, u=u, z=z, tu=tu or n, mu=mu or n)
def c(n, age, ids=(0, 0), par='p', tu=None): return dict(k='c', n=n, age=age, ids=list(ids), par=list(par), tu=tu or par[0])
W = dict(e=1950, h=30)   # 23,400 a year at 30 hours, no student
L = []
def add(name, st, want, *M, mo='2025-06', pair=False): L.append(dict(name=name, st=st, want=want, M=list(M), mo=mo, pair=pair))
# Georgia, somebody who needs no claim and one student who does. 1,950 x 0.8 - 204 = 1,356, x 0.3 = 406.8 -> 407; 768 - 407 = 361 for three, 536 - 407 = 129 for two
m, f = a('p', **W), a('q', 'FT', tu='p', mu='p')
add('GA1 married, mother works, child 3, father studies; list: mother, child, father', 'GA', 361, m, c('c', 3, par='pq'), f)
add('GA2 the same; list: child, mother, father', 'GA', 361, c('c', 3, par='pq'), m, f)
add('GA3 the same; list: mother, father, child', 'GA', 361, m, f, c('c', 3, par='pq'))
add('GA4 the same; list: father, child, mother', 'GA', 361, f, c('c', 3, par='pq'), m)
add('GA5 as GA1, and another household after it in the same calculation', 'GA', 361, m, c('c', 3, par='pq'), f, pair=True)
g = a('q', 'FT')
add('GA6 unmarried, separate returns, no ids; list: mother, child, father', 'GA', 361, m, c('c', 3, par='pq'), g)
add('GA7 the same, one id names the mother', 'GA', 361, m, c('c', 3, ('p', 0), 'pq'), g)
add('GA8 the same, both ids name the parents', 'GA', 361, m, c('c', 3, ('p', 'q'), 'pq'), g)
add('GA9 no job at all, no student mother, married; list: mother, child, father: 768 for three', 'GA', 768, a('p'), c('c', 3, par='pq'), f)
add('GA10 nobody is the parent (both ids elsewhere): aunt works, uncle studies, listed last', 'GA', 361, m, dict(c('c', 3, ('x', 'x'), 'p'), par=[]), g)
add('MO1 as GA1 in Missouri', 'MO', 361, m, c('c', 3, par='pq'), f)
add('KS1 as GA1 in Kansas', 'KS', 361, m, c('c', 3, par='pq'), f)
# Georgia's parent rule: a full-time single parent of 4 and 2 and a relative
P, R = a('p', 'FT'), a('q', 'FT')
add('GA11 single parent of 4 and 2, relative last', 'GA', 768, P, c('c', 4, ('p', 'x')), c('d', 2, ('p', 'x')), R)
add('GA12 the same, relative first', 'GA', 768, R, P, c('c', 4, ('p', 'x')), c('d', 2, ('p', 'x')))
add('GA13 the same in August 2010, before the guide', 'GA', None, P, R, c('c', 4, ('p', 'x')), c('d', 2, ('p', 'x')), mo='2010-08')
add('GA14 the same in September 2010', 'GA', None, P, R, c('c', 4, ('p', 'x')), c('d', 2, ('p', 'x')), mo='2010-09')
add('UT1 the same in Utah: the relative has a claim', 'UT', 975, P, c('c', 4, ('p', 'x')), c('d', 2, ('p', 'x')), R)
# Kansas, 80% of wages of 1,000 = 800 against alimony of 800, and a cent on either side. 800 - 204 = 596, x 0.3 = 178.8 -> 179; 536 - 179 = 357 whoever claims
w = lambda n: a(n, 'FT', e=1000, h=12)
al = lambda n, u: a(n, 'FT', u=u)
kid = c('c', 3, ('p', 'q'), 'pq')
add('KS2 wages 1,000 (first) and alimony 800.00: equal, the first claims', 'KS', 357, w('p'), al('q', 800), kid)
add('KS3 alimony 800.00 (first) and wages 1,000: equal, the first claims', 'KS', 357, al('p', 800), w('q'), kid)
add('KS4 alimony 800.01 (first) and wages 1,000: the second claims', 'KS', 357, al('p', 800.01), w('q'), kid)
add('KS5 wages 1,000 (first) and alimony 799.99: the second claims', 'KS', 357, w('p'), al('q', 799.99), kid)
# Georgia, self-employment 1,000 less 40% = 600, x 0.8 = 480; wages 600 x 0.8 = 480. 480 - 204 = 276, x 0.3 = 82.8 -> 83; 536 - 83 = 453
z = lambda n: a(n, 'FT', z=1000)
v = lambda n, e: a(n, 'FT', e=e, h=12)
add('GA15 wages 600.00 (first) and self-employment 1,000: equal, the first claims', 'GA', 453, v('p', 600), z('q'), kid)
add('GA16 wages 600.01 (first) and self-employment 1,000: the second claims', 'GA', 453, v('p', 600.01), z('q'), kid)
add('GA17 self-employment 1,000 (first) and wages 599.99: the second claims', 'GA', 453, z('p'), v('q', 599.99), kid)
# must not move
o = a('p', 'FT', e=1950, h=15)
add('WA1 two unmarried students without ids, the earner first: main 129', 'WA', None, o, a('q', 'FT'), c('c', 3, par='p'))
add('WA2 the same, the other one listed first: main 536', 'WA', None, a('q', 'FT'), o, c('c', 3, par='p'))
# Kansas couple of 650 and 600 around a relative, no ids: 600 x 0.8 - 204 = 276 -> 83; 453
add('KS6 spouse with 650, relative, spouse with 600, child 3 on their return: the second spouse claims', 'KS', 453, a('p', 'FT', e=650, h=10, tu='p', mu='p'), a('r', 'FT'), a('q', 'FT', e=600, h=10, tu='p', mu='p'), c('c', 3, par='pq'))
# Georgia: a part-time mother of a child of 3 whom both ids show, relative listed first without a job: 129 for the mother and child
add('GA18 relative (first), part-time mother with 1,950 at 15 hours, child 3', 'GA', 129, R, a('p', 'PT', e=1950, h=15), c('c', 3, ('p', 'x')))
add('GA19 the same in Kansas', 'KS', 129, R, a('p', 'PT', e=1950, h=15), c('c', 3, ('p', 'x')))
add('GA20 mother no student, her child of 3 with both ids, a relative who studies, listed last: 536', 'GA', 536, a('p'), c('c', 3, ('p', 'x')), R)
