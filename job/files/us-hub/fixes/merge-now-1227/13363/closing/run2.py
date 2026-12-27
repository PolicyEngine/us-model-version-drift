"""On a GitHub runner: first the formula check of the change, then the probe homes at the base commit without the change."""
import os, pathlib, runpy

here = pathlib.Path(__file__).parent
for script, folder, at in ((str(here / "formula_check.py"), os.environ["PROBEDIR"], "head"), (os.environ["LOCALREMOTE"], os.environ["BASEDIR"], "base")):
    os.environ.update(PROBEDIR=folder, AT=at)
    print("=====", at, flush=True)
    try:
        runpy.run_path(script, run_name="__main__")
    except SystemExit as end:
        print("ended with", end.code, flush=True)
