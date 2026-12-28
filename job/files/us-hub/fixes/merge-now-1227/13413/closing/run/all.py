"""On a GitHub runner: the count, main's formula check of the change, then the named tests at the change's head."""
import os, pathlib, runpy

here = pathlib.Path(__file__).parent
worst = 0
for script in (str(here / "count.py"), str(here / "formula_check.py"), os.environ["LOCALREMOTE"]):
    print("=====", pathlib.Path(script).name, flush=True)
    try:
        runpy.run_path(script, run_name="__main__")
    except SystemExit as end:
        print("ended with", end.code, flush=True)
        worst = worst or end.code or 0
    except Exception as err:
        print("stopped:", type(err).__name__, str(err)[:500], flush=True)
        worst = 1
raise SystemExit(worst)
