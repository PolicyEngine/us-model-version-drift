import zipfile,re,sys
import xml.etree.ElementTree as ET
z=zipfile.ZipFile(sys.argv[1]); ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
ss=[''.join(t.text or '' for t in si.iter('{%s}t'%ns['m'])) for si in ET.fromstring(z.read('xl/sharedStrings.xml'))]
wb=ET.fromstring(z.read('xl/workbook.xml')); print([s.get('name') for s in wb.iter('{%s}sheet'%ns['m'])])
n=0
for ev,row in ET.iterparse(z.open('xl/worksheets/sheet1.xml')):
    if not row.tag.endswith('}row'): continue
    d={}
    for c in row:
        v=c.find('m:v',ns); 
        if v is None: continue
        col=re.match('[A-Z]+',c.get('r')).group(); d[col]=ss[int(v.text)] if c.get('t')=='s' else v.text
    n+=1
    if n<=3: print({k:d[k] for k in list(d)[:9]})
    elif d.get('C')=='VA' and d.get('A') in('2024','2025','2026'):
        try: print(d['A'],d['B'],'rev k$',d['E'],'MWh',d['F'],'cust',d['G'],'bill',round(1000*float(d['E'])/float(d['G']),2))
        except Exception as e: print(d['A'],d['B'],e)
    row.clear()
