"""Only for a test run: a second reader's homes on main and here."""
import collections, json, pathlib, subprocess, sys, tempfile, time
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent; TREE = "/w/change-tree"; CORE = next(p for p in sys.path if "/runtime/core-" in p); sys.path.insert(0, str(HERE))
MAIN = "8aa0d397bde83a57b9c74fafeb4eab9cdb8e19ad"


def run(fams, tmp, main, name):
    json.dump(fams, open(f"{tmp}/{name}.json", "w")); out = []
    for n, tree in (("main", main), ("new", TREE)):
        code = f"import sys, runpy\nsys.argv = {[str(HERE / 'sim_own.py'), CORE, tree, f'{tmp}/{name}.json', f'{tmp}/{name}-{n}.npz']!r}\nrunpy.run_path(sys.argv[0], run_name='__main__')"
        j = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd="/")  # one at a time
        text = j.communicate()[0]
        assert not j.returncode, n + text[-2500:]
        out.append(np.load(f"{tmp}/{name}-{n}.npz")["out"])
    return out


def test_check(capsys):
    t = time.time()
    def say(*a):
        with capsys.disabled(): print("CHECK", *a, flush=True)
    import known, minors, own
    with tempfile.TemporaryDirectory() as tmp:
        main = f"{tmp}/main-tree"; git = lambda *a: subprocess.run(["git", "-C", main, *a], check=True, capture_output=True)
        subprocess.run(["git", "init", "-q", main], check=True); git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", MAIN); git("checkout", "-q", "FETCH_HEAD")
        a, b = run(known.ALL, tmp, main, "known")
        say("== by hand / main / here")
        for i, f in enumerate(known.ALL):
            say("  ", f["kind"], "|", "; ".join(f"{k}: {x} / {a['ts'.index(k[0]), i, int(k[1:]) - 1]:.0f} / {b['ts'.index(k[0]), i, int(k[1:]) - 1]:.0f}" for k, x in f["hand"].items()))
        say(f"{time.time() - t:.0f} s")
        fams = own.homes(); fams += minors.homes(); a, b = run(fams, tmp, main, "own"); W = np.array([minors.laws(f) for f in fams]).transpose(1, 2, 0, 3).astype(float); law = W[0]; off = lambda r: np.abs(r - W).min(0)
        ok = lambda r: (np.abs(r - W) < .5).all(3).any(0); far = (off(b) > off(a) + .5).any(2); x, y = ok(a), ok(b); year = lambda r: off(r).sum(2)
        rows = collections.defaultdict(list)
        for i, f in enumerate(fams): rows[f["maker"]].append(i); rows["this round" if f["maker"].startswith("this round") else "the check's 5,500"].append(i)
        for k, idx in rows.items():
            for v, name in enumerate(("tea", "snap")):
                X, Y = x[v][idx], y[v][idx]
                say(f"{k} {name}: {len(idx)} homes, both {(X & Y).sum()}, only now {(~X & Y).sum()}, ONLY MAIN {(X & ~Y).sum()}, neither {(~X & ~Y).sum()} | further in a month {far[v][idx].sum()}, further over the year {(year(b)[v][idx] > year(a)[v][idx] + .5).sum()}, most {(year(b) - year(a))[v][idx].max():.0f}")
        kinds = collections.defaultdict(lambda: [0, 0, 0, 0, 0.0])
        for i, f in enumerate(fams):
            for v in (0, 1):
                k = kinds["ts"[v], f["kind"]]; k[0] += 1; k[1] += (~x[v, i] & y[v, i]); k[2] += (x[v, i] & ~y[v, i]); k[3] += far[v, i]; k[4] = max(k[4], (year(b) - year(a))[v, i])
        for k, n in sorted(kinds.items(), key=lambda z: -z[1][3]):
            if n[3]: say(f"KIND {k}: {n[0]} homes, only now {n[1]}, only main {n[2]}, further {n[3]}, most {n[4]:.0f}")
        shown = collections.Counter(); rowof = lambda r: ",".join(f"{z:.0f}" for z in r)
        for i in np.argsort(-(year(b) - year(a)).max(0)):
            f = fams[i]
            if not far[:, i].any(): continue
            shown[f["kind"]] += 1
            if shown[f["kind"]] > 4 or sum(min(n, 4) for n in shown.values()) > 100: continue
            say(f"LOSER #{i} {f['kind']} | TEA law {rowof(law[0, i])} main {rowof(a[0, i])} here {rowof(b[0, i])} | SNAP law {rowof(law[1, i])} main {rowof(a[1, i])} here {rowof(b[1, i])} | returns {f['taxes']} couples {f['couples']}")
            say("      " + " ; ".join(f"{j + 1}: " + ",".join(f"{q}={str(z).replace(' ', '')}" for q, z in p.items() if z and q != "k12") + ("" if p.get("k12", True) else ",out-of-school") for j, p in enumerate(f["people"])))
        # The kinds of doubt left: what nobody gets right, by maker
        bad = collections.Counter((f["kind"], "ts"[v]) for i, f in enumerate(fams) for v in (0, 1) if not x[v, i] and not y[v, i]); say("neither:", dict(bad.most_common(40)))
        move = np.abs(b - a).max((0, 2)) > .5
        for name in ("minor_files_alone", "this round: alone", "this round: couple"):
            idx = [i for i in rows[name]]; say(f"{name}: moved from main {move[idx].sum()} of {len(idx)}; largest distance a year here: tea {year(b)[0][idx].max():.0f}, snap {year(b)[1][idx].max():.0f}; main: tea {year(a)[0][idx].max():.0f}, snap {year(a)[1][idx].max():.0f}")
        pair = [i for i, f in enumerate(fams) if "choice" in f]; passes = (W[:, 1][:, pair] > .5).any(0); lost = passes & (a[1][pair] > .5) & (b[1][pair] < .5); kept = np.abs(b[1][pair] - a[1][pair]) < .5; differ = (W[0, 1][pair] > .5) != (W[1, 1][pair] > .5)
        say(f"two grandparents: {len(pair)} homes, SNAP depends on the choice in {differ.any(1).sum()} of them, there main's result in every such month in {(kept | ~differ).all(1)[differ.any(1)].sum()}; homes with a month without SNAP that main and one choice have: {lost.any(1).sum()}; nothing by both choices and main pays: {((~passes) & (a[1][pair] > .5)).any(1).sum()} homes, up to {np.where(~passes, a[1][pair], 0).sum(1).max():.0f} a year, here {np.where(~passes, b[1][pair], 0).sum(1).max():.0f}")
        for i in [pair[k] for k in np.flatnonzero(lost.any(1))][:10]: say(f"LOST #{i} SNAP by the two choices {W[0, 1, i].astype(int).tolist()} {W[1, 1, i].astype(int).tolist()} main {a[1, i].astype(int).tolist()} here {b[1, i].astype(int).tolist()} TEA {b[0, i].astype(int).tolist()}", {k: [p[k] for p in fams[i]["people"]] for k in ("age", "assets", "wages")}, fams[i].get("by_month") and [p["months"] for p in fams[i]["people"]])
        # The minors for whom no entry settles anything: how the lawful SNAP splits, and what each result would be worth.
        for name in ("minor_files_alone", "this round: alone"):
            c = collections.Counter(); most = collections.defaultdict(float)
            for i in rows[name]:
                f = fams[i]; kind = f["kind"]
                if (a[1, i] > .5).any(): key = ("main's result" if np.abs(b[1, i] - a[1, i]).max() < .5 else "nothing in some month" if (b[1, i] < .5).any() else "another amount", "above the law" if (b[1, i] - law[1, i]).sum() > .5 else "below the law" if (b[1, i] - law[1, i]).sum() < -.5 else "the law"); c[key] += 1; d = abs((b[1, i] - law[1, i]).sum()); most[key] = max(most[key], d)
            say(f"{name}, SNAP over the year: " + "; ".join(f"{k[0]}, {k[1]}: {n} (up to {most[k]:.0f})" for k, n in sorted(c.items())))
        say(f"{time.time() - t:.0f} s")
