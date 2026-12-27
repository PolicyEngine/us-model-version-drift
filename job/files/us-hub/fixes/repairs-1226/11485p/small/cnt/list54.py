"""short(F): one line for a home."""
def short(d):
    o = []
    for n, p in d["people"].items():
        x = [str(p["age"])] + [k for k in ("student", "ssi", "disabled") if p[k]] + ([f"b4={p['march']} day{p['day']}"] if p["march"] is not None else [])
        for k in ("wages", "benefits", "support"):
            if p[k]: x.append(f"{k}={p[k]}" + (f"->{'+'.join(p[k+'_for']) if isinstance(p[k+'_for'], list) else p[k+'_for']}" if k != "wages" and p.get(k + "_for") else ""))
        if p["spouse"]: x.append("m")
        o.append(f"{n}({' '.join(x)})")
    return " ".join(o)
