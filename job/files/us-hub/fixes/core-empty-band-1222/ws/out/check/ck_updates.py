"""ck_states again, reading each bracket's live threshold from the parameter itself; plus uprating, rounding and backdating."""
import re, collections
src = open(__file__.replace("ck_updates", "ck_states")).read()
head, tail = src.split("# one-off cases")
head = head.replace("live = [(at(now[i], day), at(files[i][0], day, True), i, at(files[i][1], day)) for i in range(size)]", "live = [(root.a[i].threshold(day), at(files[i][0], day, True), i, root.a[i].children[comp](day)) for i in range(size)]")
head = head.replace('READS = DAYS + [', 'READS = DAYS + ["2027-01-01", "2035-06-01", ')
exec(head)
assert "root.a[i].threshold(day)" in head
from policyengine_core.parameters.operations import uprate_parameters
n = collections.Counter(); shown = []
for trial in range(8000):
    size = rnd.randint(2, 5); kind, comp = rnd.choice([(None, "rate"), ("single_amount", "amount")]); brackets = []; files = []
    marks = rnd.sample([0, 10, 20, 30, 40, 50, 60, 70, 80, 90], size)
    for m in marks:
        t = {"2015-01-01": m, **({"2020-04-06": m + rnd.choice([1, 2, 3])} if rnd.random() < .4 else {})}; v = {"2015-01-01": rnd.choice([.1, .2, .3, .4, .5])}
        files.append((t, v)); node = {"threshold": {"values": dict(t)}, comp: dict(v)}
        if rnd.random() < .8: node["threshold"]["metadata"] = {"uprating": {"parameter": rnd.choice(["i", "j"]), "rounding": {"type": rnd.choice(["nearest", "downwards", "upwards"]), "interval": rnd.choice([5, 20, 50])}}}
        brackets.append(node)
    index = lambda g: {"values": {f"{y}-01-01": 100 * g ** (y - 2015) for y in range(2015, 2036)}}
    root = ParameterNode("r", data={"a": {"brackets": brackets, "metadata": {"type": kind}}, "i": index(rnd.choice([.8, 1, 1.03, 1.2])), "j": index(rnd.choice([.9, 1.1, 1.5]))}, file_path="t.yaml")
    if rnd.random() < .5: root = root.clone()
    out = uprate_parameters(root); root = out if out is not None else root
    if rnd.random() < .5:
        for i in range(size): root.a[i].threshold.update(start="2012-01-01", stop="2014-12-31", value=files[i][0]["2015-01-01"]); root.a[i].children[comp].update(start="2012-01-01", stop="2014-12-31", value=files[i][1]["2015-01-01"])
    if rnd.random() < .5: root.clear_parent_cache(); root = pickle.loads(pickle.dumps(root))
    if rnd.random() < .3: b = rnd.randrange(size); root.a[b].threshold.update(start="2022-01-01", value=root.a[rnd.randrange(size)].threshold("2022-01-01"))
    for day in ("2012-06-01", "2015-01-01", "2018-01-01", "2021-01-01", "2023-01-01", "2030-01-01", "2035-01-01"):
        live = [(root.a[i].threshold(day), at(files[i][0], day, True), i, root.a[i].children[comp](day)) for i in range(size)]
        live = [r for r in live if r[0] is not None and r[3] is not None]; want = [(r[0], r[3]) for r in sorted(live)]
        try: got = rows(root.a, day)
        except Exception as e: got = repr(e)
        same = isinstance(got, list) and len(got) == len(want) and np.allclose(got, want) if want else True
        n["same" if same else "DIFFER"] += 1; n["shared"] += len({t for t, _ in want}) < len(want)
        if not same and len(shown) < 5: shown.append((day, files, brackets, got, want))
print("uprated, rounded, backdated, pickled, changed and read:", dict(n)); [print("  ", s) for s in shown]
tail = tail.replace("(np.int64, np.float32, np.float64)", "(np.float64,)")
exec(tail)
