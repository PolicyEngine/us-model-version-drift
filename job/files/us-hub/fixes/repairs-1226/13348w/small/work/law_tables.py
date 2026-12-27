"""The state's rates as tables: county -> row of the 2024 and the 2025 workbook, and each row's base and PS daily rates. From the workbooks' text dumps only."""
import json, re, sys
D = sys.argv[1]
TYPES = {"Registered Center": "REGISTERED_CENTER", "6 or Fewer": "SIX_OR_FEWER", "Licensed Center": "LICENSED_CENTER", "Licensed Family Home": "LICENSED_FAMILY_HOME", "Group Home": "GROUP_HOME"}
COLS = {"base": "CEGILORUX", "ps": "DFHKNQTWZ"}  # infant, preschool, school age by full, half, part time
def rows(path, sheet):
    on, out, group = False, {}, None
    for line in open(path):
        if line.startswith("=== SHEET"): on = sheet in line; continue
        if not on: continue
        cells = dict(c.split("=", 1) for c in line.rstrip("\n").split(" | ") if "=" in c)
        num = {re.match(r"[A-Z]+", k)[0]: v for k, v in cells.items()}
        kind = next((TYPES[t] for t in TYPES if t.lower() == num.get("B", "").strip().lower()), None)
        if not kind: continue
        if num.get("A"): group = num["A"].strip()
        out.setdefault(group, {})[kind] = {w: [float(num[c]) for c in COLS[w]] for w in COLS}
    return out
key = lambda n: {"ST LOUIS CITY": "ST_LOUIS_CITY_MO"}.get(n, n.replace("SAINTE ", "STE ").replace(" ", "_") + "_COUNTY_MO")
norm = lambda n: re.sub(r"\s+", " ", n.upper().replace(".", "").replace(" COUNTY", "")).strip()
old, new = rows(f"{D}/wb2024/dump.txt", "Daytime Rates 2024"), rows(f"{D}/wb2025/dump.txt", "Daytime Rates 2025")
c24, c25 = {}, {}
text = open(f"{D}/wb2024/dump.txt").read()
micro = re.search(r"MICROPOLITAN COUNTIES ARE:\s*([^\n|]+)", text)[1]; rest = re.search(r"REMAINDER OF THE STATE COUNTIES ARE:\s*([^\n|]+)", text)[1]
for g in old:
    names = micro if g.startswith("Micropolitan") else rest if g.startswith("Remainder") else g
    for n in re.split(r",| and ", names):
        if norm(n): c24[key(norm(n))] = g
sheet = text25 = open(f"{D}/wb2025/dump.txt").read().split("=== SHEET Breakdown")[1]
order = list(new)
where = dict(A=0, B=0, C=0, D=1, E=1, F=1, G=2, H=2, I=2, J=3, K=3, L=3, M=4, N=4, O=4)
for col, row, name in re.findall(r"(?:^|\| )([A-Z]+)(\d+)=([^|\n]+)", sheet, re.M):
    if int(row) > 1 and col in where: c25[key(norm(name))] = order[where[col]]
print("groups", len(old), len(new), [len(v) for v in (*old.values(), *new.values())]); print(order)
print("counties", len(c24), len(c25), sorted(set(c24) ^ set(c25)))
law = dict(old=old, new=new, c24=c24, c25=c25); json.dump(law, open(sys.argv[2], "w"))
A, T = ("infant", "preschool", "school age"), ("full", "half", "part")
for w in COLS:
    fall = []; n = 0; seen = set()
    for c in c24:
        for t in TYPES.values():
            for i in range(9):
                o, m = old[c24[c]][t][w][i], new[c25[c]][t][w][i]; k = (c24[c], c25[c], t, i); 
                if k in seen: continue
                seen.add(k); n += 1
                if m < o - 1e-9: fall.append((round(o - m, 4), o, m, c, t, A[i // 3], T[i % 3]))
    fall.sort(reverse=True); print(w, "cells", n, "fall", len(fall), "by more than five cents", sum(f[0] > .05 for f in fall))
    for f in [f for f in fall if f[6] == "full" and f[0] > .05][:40]: print("  ", f)
