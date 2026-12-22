"""Tie each results file to the model code that made it, so results from an earlier edit are never reused."""
import hashlib, json, os, sys
OUT = "/w/us-hub/fixes/deeming-speed-1221/ws/out"


def loaded_code():
    """A digest of every loaded policyengine_us module and formula file, and a check that they share one root."""
    import policyengine_us
    from policyengine_us import CountryTaxBenefitSystem
    root = os.path.dirname(os.path.dirname(os.path.abspath(policyengine_us.__file__)))
    paths = {m.__file__ for n, m in list(sys.modules.items()) if n.startswith("policyengine_us") and getattr(m, "__file__", None)}
    import lib
    paths |= {f.__code__.co_filename for v in lib.system().variables.values() for f in v.formulas.values()}
    outside = sorted(p for p in paths if "policyengine_us" in p and not os.path.abspath(p).startswith(root + "/"))
    assert not outside, outside[:5]
    total = hashlib.sha256()
    for path in sorted(p for p in paths if os.path.exists(p)):
        total.update(os.path.relpath(os.path.abspath(path), root).encode() + open(path, "rb").read())
    return total.hexdigest()[:16], len(paths)


def check(output):
    """Refuse to add to a results file that other code made."""
    code, files = loaded_code()
    path = f"{OUT}/stamp-{output}.json"  # One file for each output, so runs side by side don't overwrite each other's.
    stamps = json.load(open(path)) if os.path.exists(path) else {}
    if os.path.exists(f"{OUT}/{output}") and stamps.get(output) != code:
        raise SystemExit(f"{output} came from other code ({stamps.get(output)}, now {code}); move it away first")
    stamps[output] = code
    json.dump(stamps, open(path, "w"), indent=1)
    print("code", code, "from", files, "files for", output, flush=True)
