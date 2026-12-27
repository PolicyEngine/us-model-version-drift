"""Writes the made-up homes as YAML cases, one per state, with and without parent ids; expected amounts are count.py's for main or for the new commit."""
import importlib.util, sys
s=importlib.util.spec_from_file_location('c','/w/us-hub/fixes/repairs-1226/13072w/small/work/count.py'); c=importlib.util.module_from_spec(s); s.loader.exec_module(c)
def cases(H, which):
    out=[]
    for with_ids in (True, False):
        for st in c.HH+c.CH:
            month='2026-08' if st=='IN' else '2027-01'; y=month[:4]
            P=[];M=[];T=[];S=[];F=[];HH=[];snap=[];inel=[]; hs=[h for h in H if h['st']==st]
            for k,h in enumerate(hs):
                A,C=h['A'],h['C']; ex=c.by_main(h) if which=='main' else c.by_new(h,with_ids)
                nm=[f'h{k}a{i}' for i in range(len(A))]+[f'h{k}c{i}' for i in range(len(C))]
                for i,a in enumerate(A):
                    x=[f'person_id: {i+1}'] if with_ids else []
                    x.append(f'age: {a["age"]}')
                    if a['study']: x.append({'FT':'is_full_time_college_student','PT':'is_part_time_college_student'}[a['study']]+': true')
                    if a['hours']: x+= [f'weekly_hours_worked_before_lsr: {a["hours"]}',f'employment_income_before_lsr: {a["pay"]*12}']
                    P.append(f'      {nm[i]}: {{{", ".join(x)}}}'); inel.append(c.needs(a) and i not in ex)
                for j,q in enumerate(C):
                    x=[f'age: {q["age"]}']
                    if with_ids:
                        p1,p2=c.ids(h,q); x=[f'person_id: {len(A)+j+1}']+x+[f'parent_1_id: {p1}']+([f'parent_2_id: {p2}'] if p2 else [])
                    P.append(f'      {nm[len(A)+j]}: {{{", ".join(x)}}}'); inel.append(False)
                for u in sorted({a['mu'] for a in A}): M.append([nm[i] for i,a in enumerate(A) if a['mu']==u])
                M+= [[n] for n in nm[len(A):]]
                for u in sorted({a['tu'] for a in A}): T.append([nm[i] for i,a in enumerate(A) if a['tu']==u]+[nm[len(A)+j] for j,q in enumerate(C) if q['tu']==u])
                F.append(nm); S.append(nm); snap.append(c.amount(h,ex))
            g=lambda name,one,rows,extra='':[f'    {name}:']+[f'      {one}{i}: {{members: [{", ".join(r)}]{extra}}}' for i,r in enumerate(rows)]
            L=[f'- name: Homes {st} {"with" if with_ids else "without"} ids',f'  period: {y}','  absolute_error_margin: 0','  input:','    people:']+P
            L+=g('marital_units','m',M)+g('families','f',F)+g('tax_units','t',T)+g('spm_units','s',S,f', tanf: 0, meets_snap_categorical_eligibility: {{{month}: false}}, snap_utility_allowance: {{{month}: 0}}')+g('households','h',F,f', state_code: {st}')
            L+=['  output:','    snap:',f'      {month}: {snap}','    is_snap_ineligible_student:',f'      {month}: [{", ".join("true" if v else "false" for v in inel)}]']
            out.append('\n'.join(L))
    return '\n\n'.join(out)+'\n'
if __name__=='__main__':
    import json
    H=c.homes(); D='/w/us-hub/fixes/repairs-1226/13072w/small/'
    R=json.load(open(D+'work/check_rows.json'))
    CH={'R1':536,'R2':536,'R3':536,'R6':546,'R7':536,'R8':129,'A2':361}   # rows that go back to main's amount
    out=[]
    for r in R:
        n=len(r['ad']); want=CH.get(r['k'],r['new'])
        if r['k'] in CH: assert want==r['main'],r
        L=[f"- name: Row {r['k']} {r['t']}",f"  period: {r['mo'][:4]}",'  absolute_error_margin: 0','  input:','    people:']
        for i,(s_,w,hr) in enumerate(r['ad']):
            x=[f'person_id: {i+1}','age: 30',{'FT':'is_full_time_college_student: true','PT':'is_part_time_college_student: true'}[s_]]
            if w: x+=[f'employment_income_before_lsr: {w}',f'weekly_hours_worked_before_lsr: {hr}']
            L.append(f"      a{i+1}: {{{', '.join(x)}}}")
        for j,(a,p,q) in enumerate(r['ch']):
            L.append(f"      c{j+1}: {{person_id: {n+j+1}, age: {a}, parent_1_id: {p}"+(f', parent_2_id: {q}' if q else '')+'}')
        al=[f'a{i+1}' for i in range(n)]; cl=[f'c{j+1}' for j in range(len(r['ch']))]
        mu=[[al[i] for i in g] for g in r['couples']]; mu+=[[x] for x in al+cl if not any(x in m for m in mu)]
        tu=[[al[i]]+[cl[j] for j,g in enumerate(r['ch']) if g[1]==i+1] for i in range(n)]
        g=lambda nm,rows,e='':[f'    {nm}:']+[f'      {nm[0]}{i}: {{members: [{", ".join(x)}]{e}}}' for i,x in enumerate(rows)]
        m=r['mo']
        L+=g('marital_units',mu)+g('families',[al+cl])+g('tax_units',tu)+g('spm_units',[al+cl],f', tanf: 0, meets_snap_categorical_eligibility: {{{m}: false}}, snap_utility_allowance: {{{m}: 0}}')+g('households',[al+cl],f", state_code: {r['st']}")
        L+=['  output:','    snap:',f"      {m}: {want}"]
        out.append('\n'.join(L))
    open(D+'probe.yaml','w').write(open(D+'work/rows.yaml').read().rstrip('\n')+'\n\n'+'\n\n'.join(out)+'\n\n'+cases(H,'new'))
    print(len(out),'check rows')
