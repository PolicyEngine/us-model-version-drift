from policyengine_us.system import system
import json
P=system.parameters
out={}
for y in range(2026,2037):
    p=P(f"{y}-01-01").gov.irs
    out[y]=dict(index=float(p.uprating),joint=float(p.deductions.standard.aged_or_blind.amount.JOINT),separate=float(p.deductions.standard.aged_or_blind.amount.SEPARATE),widow=float(p.deductions.standard.aged_or_blind.amount.SURVIVING_SPOUSE),single=float(p.deductions.standard.aged_or_blind.amount.SINGLE),qbi=float(p.deductions.qbi.deduction_floor.amount.calc(1e6)),qbi_test=float(p.deductions.qbi.deduction_floor.amount.thresholds[1]),inv=float(p.credits.eitc.phase_out.max_investment_income),start0=float(p.credits.eitc.phase_out.start.calc(0)),amt=float(p.income.amt.brackets.thresholds[1]))
json.dump(out,open("/w/us-hub/fixes/fed-after-2027-12952/amounts.json","w"),indent=1); print(json.dumps(out))
