"""Only for a test run: an independent reader's homes, main and this change one after the other."""
import collections, json, pathlib, subprocess, sys, tempfile, time
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent; TREE = "/w/change-tree"; CORE = next(p for p in sys.path if "/runtime/core-" in p); sys.path.insert(0, str(HERE))
MAIN = "8aa0d397bde83a57b9c74fafeb4eab9cdb8e19ad"


def run(homes, tmp, main, name, *more):
    json.dump(homes, open(f"{tmp}/{name}.json", "w")); out = []
    for n, tree in (("main", main), ("here", TREE)):
        end = "json" if more else "npz"; argv = [str(HERE / "rd_sim.py"), CORE, tree, f"{tmp}/{name}.json", f"{tmp}/{name}-{n}.{end}", *more]
        j = subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys, runpy\nsys.argv = {argv!r}\nrunpy.run_path(sys.argv[0], run_name='__main__')"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd="/")
        assert not j.returncode, n + j.stdout[-2500:]
        out.append(json.load(open(argv[4])) if more else np.load(argv[4])["out"])
    return out


def test_read(capsys):
    t = time.time()
    def say(*a):
        with capsys.disabled(): print("READ", *a, flush=True)
    import more_homes, rd_homes_a, rd_homes_b as H
    with tempfile.TemporaryDirectory() as tmp:
        main = f"{tmp}/main-tree"; git = lambda *a: subprocess.run(["git", "-C", main, *a], check=True, capture_output=True)
        subprocess.run(["git", "init", "-q", main], check=True); git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", MAIN); git("checkout", "-q", "FETCH_HEAD")
        HAND = H.HAND + more_homes.HAND; a, b = run(HAND, tmp, main, "hand"); say("== by hand / main / here")
        for i, f in enumerate(HAND):
            say("  ", f["kind"], "|", "; ".join(f"{k}: {x} / {a['ts'.index(k[0]), i, int(k[1:]) - 1]:.0f} / {b['ts'.index(k[0]), i, int(k[1:]) - 1]:.0f}" for k, x in f["hand"].items()), "| year TEA", f"{a[0, i].sum():.0f} / {b[0, i].sum():.0f} SNAP {a[1, i].sum():.0f} / {b[1, i].sum():.0f}")
        some = [H.hand(n, *x) for n, x in {"boy": ([H.mother(), H.child(), H.p(17, assets=2900)], H.alone(3), {}), "man": ([H.mother(), H.child(), H.p(42, assets=2900)], H.alone(3), {}), "grandparents": ([H.p(52), H.p(50, assets=2900), H.p(6, id1=91, id2=92)], [[0, 1, 2]], {}, [[0, 1]])}.items()]
        x, y = run(some, tmp, main, "years", "early"); c = collections.Counter(); ex = {}
        for k in x:
            kind = "same" if x[k] == y[k] else "MAIN ANSWERS, HERE IT STOPS" if y[k].startswith("STOPS") and not x[k].startswith("STOPS") else "only here" if x[k].startswith("STOPS") and not y[k].startswith("STOPS") else "other"; c[kind] += 1
            if kind != "same": ex.setdefault((kind, k.split(" | ")[0], k.split(" | ")[2]), []).append((k.split(" | ")[1], x[k][:60], y[k][:120]))
        say("2013 to 2020:", dict(c))
        for k, v in list(ex.items())[:40]: say("  ", k, v[0], "to", v[-1][0])
        p, q = run([], tmp, main, "earlier", "grandparents"); say("== grandparents in earlier years [TEA, SNAP]: main / here")
        for k in p: say("  ", k, p[k], q[k])
        homes = [{**f, "group": f"{n}: {f['group']}"} for n, z in (("5,400", rd_homes_a.homes()), ("2,600", H.homes()), ("more", more_homes.homes())) for f in z]; a, b = run(homes, tmp, main, "own"); W = np.array([H.laws(f) for f in homes]).transpose(1, 2, 0, 3).astype(float)
        off = lambda r: np.abs(r - W).min(0); ok = lambda r: (np.abs(r - W) < .5).all(3).any(0); far = (off(b) > off(a) + .5).any(2); X, Y = ok(a), ok(b); year = lambda r: np.abs(r - W).sum(3).min(0)
        strict = (np.abs(b - W).sum(3) > np.abs(a - W).sum(3) + .5).any(0)
        groups = collections.defaultdict(list)
        for i, f in enumerate(homes): groups[f["group"]].append(i)
        groups["all"] = list(range(len(homes)))
        for n in ("5,400", "2,600", "more"): groups[n] = [i for i, f in enumerate(homes) if f["group"].startswith(n)]
        for g, r in groups.items():
            for v, n in enumerate(("TEA", "SNAP")):
                p, q = X[v][r], Y[v][r]; say(f"{g} | {n}: {len(r)} homes, both {(p & q).sum()}, only here {(~p & q).sum()}, only main {(p & ~q).sum()}, neither {(~p & ~q).sum()}, further in a month {far[v][r].sum()}, further over the year {(year(b)[v][r] > year(a)[v][r] + .5).sum()} (most {(year(b) - year(a))[v][r].max():.0f}), further by one of two choices {strict[v][r].sum()}, moved {(np.abs(b[v][r] - a[v][r]) > .5).any(1).sum()}, largest distance here {year(b)[v][r].max():.0f}, main {year(a)[v][r].max():.0f}")
        kinds = collections.defaultdict(lambda: [0, 0, 0, 0, 0.0])
        for i, f in enumerate(homes):
            for v in (0, 1):
                k = kinds["ts"[v], f["group"], f["kind"] if "reports one more" in f["group"] or far[v, i] else "-"]; k[0] += 1; k[1] += (~X[v, i] & Y[v, i]); k[2] += (X[v, i] & ~Y[v, i]); k[3] += far[v, i]; k[4] = max(k[4], (year(b) - year(a))[v, i])
        for k, n in sorted(kinds.items(), key=lambda z: -z[1][3])[:60]: say(f"KIND {k}: {n[0]} homes, only here {n[1]}, only main {n[2]}, further {n[3]}, most {n[4]:.0f}")
        seen = collections.Counter(); line = lambda r: ",".join(f"{z:.0f}" for z in r)
        for i in np.argsort(-(year(b) - year(a)).max(0)):
            f = homes[i]; key = (f["group"], tuple(far[:, i]))
            if not far[:, i].any() or seen[key] >= 9: continue
            seen[key] += 1
            say(f"FURTHER #{i} {f['group']}: {f['kind']} | TEA law {line(W[0, 0, i])} main {line(a[0, i])} here {line(b[0, i])} | SNAP law {line(W[0, 1, i])} main {line(a[1, i])} here {line(b[1, i])} | returns {f['returns']} couples {f['couples']}")
            say("      " + " ; ".join(f"{j + 1}: " + ",".join(f"{q}={str(z).replace(' ', '')}" for q, z in p.items() if z and q != "k12") + ("" if p["age"] > 17 or p["k12"] else ",out-of-school") for j, p in enumerate(f["people"])))
        r = [i for g in groups if ": two grandparents" in g for i in groups[g]]; best = W[:, 0].max(0).sum(1)
        say(f"two grandparents: TEA by the better choice against here, most a year {(best - b[0].sum(1))[r].max():.0f}, against main {(best - a[0].sum(1))[r].max():.0f}")
        z = [i for i in r if (np.abs(W[0, 1, i] - W[1, 1, i]) > .5).any()]; lose = [i for i in z if ((b[1, i] < .5) & (a[1, i] > .5) & (W[:, 1, i].max(0) > .5)).any()]
        say(f"two grandparents: SNAP depends on the choice in {len(z)}, nothing here in a month that main and one choice pay: {len(lose)}")
        for i in lose[:12]: say(f"CHOICE #{i} {homes[i]['group']} {homes[i]['kind']} SNAP by the choices {line(W[0, 1, i])} | {line(W[1, 1, i])} main {line(a[1, i])} here {line(b[1, i])} TEA {line(b[0, i])}", [{k: q.get(k) for k in ("age", "wages", "assets", "months")} for q in homes[i]["people"]])
        say(f"{time.time() - t:.0f} s")
