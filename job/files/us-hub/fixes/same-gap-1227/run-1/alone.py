"""Chosen homes, each calculated alone and for the full year: with blanks, and with every plain input of every member stored at its default. picks.py names them."""
import os, sys
import numpy as np
F, PRN, OUT, TREE = sys.argv[1:5]
sys.path.insert(0, F)
import homes as H, picks
import runpy
sys.argv = [sys.argv[0], F, PRN, OUT, TREE]
W = runpy.run_path(F + "/worker.py", run_name="worker")
pr = int(PRN)
rows = list(H.entries(pr))
shown = [x for x in picks.SHOW.get(pr, ()) if x in W["V"]]
for tag, (label, want) in picks.PICKS[pr].items():
    found = [(f, e) for f, e in rows if label in f["label"] and all(e[k] == x for k, x in want.items())]
    if len(found) != 1:
        print("PICK", tag, "fits", len(found)); continue
    f, e = found[0]
    out = []
    for filled in (False, True):
        try:
            out.append(round(float(W["amounts"]([(f, e)], filled, months=None, every=True)[0]), 2))
        except Exception as x:
            out.append(f"{type(x).__name__}: {str(x)[:120]}")
    more = ""
    if shown:
        sim = W["Simulation"](situation=H.situation(pr, [(f, e)]))
        more = " ".join(f"{n}={np.round(np.asarray(sim.calculate(n, H.Y + '-01' if W['V'][n].definition_period == 'month' else H.Y), dtype=float), 2).tolist()}" for n in shown)
    print(f"ALONE {pr} {tag} | blank {out[0]} | stored {out[1]} | law {f['law']:.2f} | {more}", flush=True)
