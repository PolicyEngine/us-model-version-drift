"""Only for a test run: homes with a mother and a man, single homes, and homes in other states, on main and here."""
import collections, json, pathlib, subprocess, sys, tempfile, time
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent; TREE = "/w/change-tree"; CORE = next(p for p in sys.path if "/runtime/core-" in p); sys.path.insert(0, str(HERE))
MAIN = "8aa0d397bde83a57b9c74fafeb4eab9cdb8e19ad"


def fewer(f):
    """Somebody reports own children whom no id shows, but fewer than there are minors with one id that names nobody in the home."""
    P = f["people"]; one = sum(p["age"] < 18 and sum(z > 100 for z in p["ids"]) == 1 and sum(z > 0 for z in p["ids"]) == 1 for p in P)
    return any(0 < p["own"] - sum(i + 1 in q["ids"] for q in P) < one for i, p in enumerate(P))


def test_look(capsys):
    t = time.time()
    def say(*a):
        with capsys.disabled(): print("LOOK", *a, flush=True)
    import look_homes as H
    homes = H.SINGLE + H.draw(); drawn = len(homes); homes += H.elsewhere()
    with tempfile.TemporaryDirectory() as tmp:
        main = f"{tmp}/main-tree"; git = lambda *a: subprocess.run(["git", "-C", main, *a], check=True, capture_output=True)
        subprocess.run(["git", "init", "-q", main], check=True); git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", MAIN); git("checkout", "-q", "FETCH_HEAD")
        json.dump(homes, open(f"{tmp}/drawn_for_look.json", "w")); got = {}; two = {}
        for n, tree in (("main", main), ("here", TREE)):
            argv = [str(HERE / "look_sim.py"), CORE, tree, f"{tmp}/drawn_for_look.json", f"{tmp}/{n}.npz"]
            j = subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys, runpy\nsys.argv = {argv!r}\nrunpy.run_path(sys.argv[0], run_name='__main__')"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd="/")
            assert not j.returncode, n + j.stdout[-2500:]
            z = np.load(argv[4]); got[n] = z["out"]; two[n] = z["two"]; say(f"{n} done after {time.time() - t:.0f} s")
    a, b, line = got["main"], got["here"], lambda r: ",".join(f"{z:.0f}" for z in r)
    say("== single homes: by hand | main | here")
    for i, f in enumerate(H.SINGLE):
        want = f["by_hand"].split(); cell = lambda r, k: f"{r['ts'.index(k[0]), i, int(k[1:]) - 1]:.0f}"
        say("  ", f["note"], "|", "; ".join(f"{k}: {x} | {cell(a, k)} | {cell(b, k)}" for k, x in zip(want[::2], want[1::2])), f"| year TEA {a[0, i].sum():.0f} | {b[0, i].sum():.0f} SNAP {a[1, i].sum():.0f} | {b[1, i].sum():.0f} | two families {two['here'][i]:.0f}")
    other = np.abs(a - b)[:, drawn:].max((0, 2)) > .5; say(f"other states: {len(other)} homes, moved {int(other.sum())}")
    ours = list(range(len(H.SINGLE), drawn)); law = np.zeros((2, 2, len(homes), 12))
    for i in ours: law[:, :, i] = H.lawful(homes[i])
    away = lambda r: np.abs(r - law).min(0); ok = lambda r: (np.abs(r - law) < .5).all(3).any(0); year = lambda r: np.abs(r - law).sum(3).min(0); X, Y = ok(a), ok(b)
    groups = collections.defaultdict(list)
    for i in ours:
        f = homes[i]; g = f["group"]; groups[g].append(i)
        if g.startswith("a mother, a man"):
            k = f["note"].split(", "); his = "his" in f["note"].split(", ")[-1].split(" + "); groups[k[0] + ", all"].append(i); groups[f"{k[0]}, some of the minors are his: {his}"].append(i)
            if fewer(f): groups["mother and man, somebody reports fewer than there are minors with one id"].append(i)
    far = (away(b) > away(a) + .5).any(2); extra = year(b) - year(a)
    for g, r in sorted(groups.items()):
        for v, w in enumerate(("TEA", "SNAP")):
            p, q = X[v][r], Y[v][r]; under = (law[0, v][r].sum(1) - b[v][r].sum(1)).max(); over = (b[v][r].sum(1) - law[0, v][r].sum(1)).max()
            say(f"{g} | {w}: {len(r)} homes, both {(p & q).sum()}, only here {(~p & q).sum()}, only main {(p & ~q).sum()}, neither {(~p & ~q).sum()}, further in a month {far[v][r].sum()}, closer in a month {((away(b) + .5 < away(a)).any(2))[v][r].sum()}, further over the year {(extra[v][r] > .5).sum()}, most {extra[v][r].max():.0f}, moved {(np.abs(b - a)[v][r] > .5).any(1).sum()}, from the law a year here: up to {under:.0f} too little and {over:.0f} too much, largest distance here {year(b)[v][r].max():.0f}, main {year(a)[v][r].max():.0f}")
    seen = collections.Counter(); shown = 0
    row = lambda i: " ; ".join(f"{j + 1}: " + ",".join(f"{q}={str(z).replace(' ', '')}" for q, z in p.items() if z and q != "school" and z != [0, 0]) for j, p in enumerate(homes[i]["people"]))
    for i in sorted(ours, key=lambda i: -extra[:, i].max()):
        if not far[:, i].any() and not (X & ~Y)[:, i].any(): continue
        f = homes[i]; shown += 1
        if shown > 60: break
        say(f"FURTHER #{i} {f['group']}: {f['note']} | further in TEA {far[0, i]}, SNAP {far[1, i]}, only main TEA {(X & ~Y)[0, i]}, SNAP {(X & ~Y)[1, i]} | TEA law {law[0, 0, i, 0]:.0f} main {a[0, i, 0]:.0f} here {b[0, i, 0]:.0f} | SNAP law {line(law[0, 1, i][[0, 9]])} main {line(a[1, i][[0, 9]])} here {line(b[1, i][[0, 9]])} | year SNAP law {law[0, 1, i].sum():.0f} main {a[1, i].sum():.0f} here {b[1, i].sum():.0f} | returns {f['returns']} | {row(i)}")
    r = [i for i in ours if homes[i]["settled"]]; bad = [i for i in r if not Y[:, i].all()]; say(f"with the false entry for everybody: {len(r)} homes, not right here {len(bad)}, marked as two families {int(sum(two['here'][i] > 0 for i in r))}, of the ones not right {int(sum(two['here'][i] > 0 for i in bad))}, most a year here {max([year(b)[1, i] for i in bad] + [0]):.0f}, main {max([year(a)[1, i] for i in bad] + [0]):.0f}")
    for i in bad[:10]: say(f"NOT SETTLED #{i} {homes[i]['note']} | TEA law {law[0, 0, i, 0]:.0f} main {a[0, i, 0]:.0f} here {b[0, i, 0]:.0f} | SNAP law {line(law[0, 1, i][[0, 9]])} main {line(a[1, i][[0, 9]])} here {line(b[1, i][[0, 9]])} | returns {homes[i]['returns']} | {row(i)}")
    say(f"{time.time() - t:.0f} s")
