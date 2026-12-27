"""On a GitHub runner: the tests at the final commit, the formula check of the change, then the new homes at the base commit without the change."""
import os, pathlib, runpy, shutil

here = pathlib.Path(__file__).parent
remote = os.environ["LOCALREMOTE"]
for script, folder, at in ((remote, os.environ["PROBEDIR"], "head"), (str(here / "formula_check.py"), os.environ["PROBEDIR"], "head"), (remote, os.environ["BASEDIR"], "base")):
    shutil.rmtree("/w/change-tree", ignore_errors=True)
    os.environ.update(PROBEDIR=folder, AT=at)
    print("=====", pathlib.Path(script).name, at, flush=True)
    try:
        runpy.run_path(script, run_name="__main__")
    except SystemExit as end:
        print("ended with", end.code, flush=True)
