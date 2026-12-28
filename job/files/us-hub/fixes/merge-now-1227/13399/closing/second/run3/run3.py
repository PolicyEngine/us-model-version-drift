"""On a GitHub runner: main's formula check of the change, the count of made-up homes, then the named tests at the change's head."""
import os, pathlib, runpy, subprocess, sys

here = pathlib.Path(__file__).parent
worst = 0
for script in (str(here / "formula_check.py"), str(here / "count_homes.py"), os.environ["LOCALREMOTE"]):
    print("=====", pathlib.Path(script).name, flush=True)
    try:
        runpy.run_path(script, run_name="__main__")
    except SystemExit as end:
        print("ended with", end.code, flush=True)
        worst = worst or end.code or 0
    except subprocess.CalledProcessError as error:
        print("STOPPED:", error, (error.stderr or "")[-1500:], flush=True)
        worst = 1
raise SystemExit(worst)
