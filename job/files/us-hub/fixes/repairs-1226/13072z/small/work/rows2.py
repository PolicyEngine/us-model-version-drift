"""The description's table rows: the 46 of the last description and the new ones. (key, state, month, adults (study, hours, wages a year, [return], [marriage], [age], [other income a year], [self-employment a year], [own ids]), children (age, id 1, id 2, return), before, main, now)"""
import importlib.util, sys
sys.dont_write_bytecode = True
s = importlib.util.spec_from_file_location('rows', '/w/us-hub/fixes/repairs-1226/13072y/small/work/rows.py'); O = importlib.util.module_from_spec(s); s.loader.exec_module(O)
J, F, FE = O.J, O.F, O.FE
def a(t, tu, mu, u=0, z=0, ids=(0, 0)): return (*t, tu, mu, 30, u, z, ids)
W, Q = ('FT', 19, 34320), ('FT', 0, 0)
NEW = [
 ('GA single parent 4 2, relative', 'GA', J, [F, F], [(4, 1, 81, 0), (2, 1, 81, 0)], 768, 768, 768),
 ('GA the same, relative 23,400', 'GA', J, [F, FE], [(4, 1, 81, 0), (2, 1, 81, 0)], 768, 768, 768),
 ('GA the same, relative 23,400 listed first', 'GA', J, [FE, F], [(4, 2, 81, 1), (2, 2, 81, 1)], 572, 572, 768),
 ('MO single parent 4 2, relative', 'MO', J, [F, F], [(4, 1, 81, 0), (2, 1, 81, 0)], 768, 768, 975),
 ('KS wages 34,320, alimony 34,200, 3 8 9', 'KS', J, [a(W, 0, 0), a(Q, 1, 1, 34200)], [(3, 1, 2, 0), (8, 1, 2, 0), (9, 1, 2, 0)], 0, 353, 353),
 ('KS the same, other order', 'KS', J, [a(Q, 0, 0, 34200), a(W, 1, 1)], [(3, 1, 2, 0), (8, 1, 2, 0), (9, 1, 2, 0)], 0, 0, 353),
 ('WA unmarried, first 23,400 with own parent ids, 3 without', 'WA', J, [a(FE, 0, 0, ids=(95, 96)), a(Q, 1, 1)], [(3, 0, 0, 1)], 361, 129, 129),
 ('KS couple 650 and 600, no ids, 3 on their return, relative', 'KS', J, [a(('FT', 10, 7800), 0, 0), a(('FT', 10, 7200), 0, 0), a(Q, 2, 2)], [(3, 0, 0, 0)], 740, 441, 453),
 ('KS couple with 3, one 7,800, part-time single parent 2 with 23,400', 'KS', J, [F, ('FT', 10, 7800), ('PT', 15, 23400)], [(3, 1, 2, 0), (2, 3, 81, 2)], 610, 884, 572),
 ('UT aunt, single parent 8 3', 'UT', J, [F, F], [(8, 2, 81, 1), (3, 2, 81, 1)], 975, 768, 975),
 ('KS 650.01 and 650.00', 'KS', J, [('FT', 10, 7800.12), ('FT', 10, 7800)], [(3, 1, 2, 0)], 517, 441, 441),
 ('WA self-employed 16,800, wages 9,600', 'WA', J, [a(Q, 0, 0, 0, 16800), a(('FT', 12, 9600), 1, 1)], [(3, 1, 2, 1)], 469, 429, 429),
]
def homes():
    out = []
    for key, st, mo, ad, ch, b, n, w in O.ROWS + NEW:
        A = []
        for i, x in enumerate(ad):
            x = list(x) + [i, i, 30, 0, 0, (0, 0)][len(x) - 3:]; A.append(dict(s=x[0], h=x[1], e=x[2], yeare=x[2], u=x[6], yearu=x[6], z=x[7], yearz=x[7], tu=x[3], mu=x[4], age=x[5], ids=list(x[8])))
        out.append(dict(name=key, st=st, mo=mo, A=A, C=[dict(age=c[0], ids=[c[1], c[2]], par=[], tu=c[3]) for c in ch], src='row', want=dict(before=b, main=n, now=w)))
    return out
