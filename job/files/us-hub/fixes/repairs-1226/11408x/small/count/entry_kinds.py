"""The kind of a family by its entries alone, as the model sees them."""
def label(h):
    ps = h["people"]; e = h["entered"]; inside = {q["id"] for q in ps}; most = dict(all=2, one=1, none=0)[e["ids"]]
    link = {q["id"]: [x for x in q.get("parents") or [] if x in inside][:most] for q in ps}; filers = {x for f, _ in h["returns"] for x in f}; runs = next((q["id"] for q in ps if q["id"] == "a"), ps[0]["id"])
    def parent(q): return any(q["id"] in v for v in link.values()) or e["own"] and any(q["id"] in (k.get("parents") or []) for k in ps)
    oldest = max(q["age"] for q in ps); youngest = min(q["age"] for q in ps)
    def cares(q): return e["head"] and q["id"] == runs or q.get("spouse") in inside or q["age"] >= 18 and parent(q) or not e["head"] and q["age"] == oldest and (q["age"] > youngest or q["age"] >= 18)
    def open_gaps(q): return [q["age"] - k["age"] for k in ps if k is not q and (k["age"] < 18 or k.get("student")) and not set(link[q["id"]]) & set(link[k["id"]]) and len(link[k["id"]]) < 2]
    def held(q): return sum(g["amount"] for k in ps for g in k.get("gets") or [] if holder(h, k, g) == q["id"])
    out = set()
    for q in ps:
        if cares(q): continue
        gaps = open_gaps(q); earns = (q.get("wages") or 0) + (q.get("business") or 0)
        if q["age"] >= 21 and q["id"] not in filers and q.get("ssi") and e["ssi"] == "entered" and max(gaps, default=0) >= 15 and (earns > 0 or (q.get("other") or 0) + (q.get("rental") or 0) + held(q) > 0): out.add("dependent on SSI who could be a parent")
        if q["age"] in (19, 20) and earns > 0 and q.get("student") and (q["student"] == "full" and e["school"] == "all" or q.get("incapacitated") or q.get("ssi")):
            if any(k.get("alien") for k in ps): out.add("working student next to somebody without a status")
            elif max(gaps, default=0) >= 15: out.add("working student who could be a parent, 15 years or more")
            elif max(gaps, default=0) >= 13: out.add("working student, a child 13 or 14 years younger, no parent ids")
    for k in ("dependent on SSI who could be a parent", "working student next to somebody without a status", "working student who could be a parent, 15 years or more", "working student, a child 13 or 14 years younger, no parent ids"):
        if k in out: return k
    return None
from sweep_homes_wa import holder
