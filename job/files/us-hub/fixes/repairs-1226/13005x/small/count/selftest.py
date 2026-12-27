import sys; sys.dont_write_bytecode = True; sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
import fam; ok = fam.check()
for name in ('household B', 'applies later', 'sister asks in January'):
    f = next(f for n, f, _ in fam.CHECKS if n == name); print(name, f['recorded'], f['log'], f['lapse'], [''.join('X' if e else '.' for e in x) for x in f['exempt']])
s = fam.situation([dict(fam.CHECKS[6][1], id=1)]); print(s['spm_units'], list(s['people']))
