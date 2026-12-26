"""On a GitHub runner, or here: runs small scripts of this folder one after the other. TALLY: commands with ";", for example "check_table_wa.py;tally_file_wa.py FOLDER -own". TALLYOUT: the folder for what they print, 1.txt, 2.txt and so on."""
import os, pathlib, subprocess, sys

here = pathlib.Path(__file__).resolve().parent; out = pathlib.Path(os.environ.get("TALLYOUT", "out/count-tally-wa")).resolve(); out.mkdir(parents=True, exist_ok=True); bad = 0
for n, command in enumerate(os.environ["TALLY"].split(";"), 1):
    name, *rest = command.split()
    done = subprocess.run([sys.executable, "-B", str(here / name), *rest], capture_output=True, text=True); text = done.stdout + done.stderr[-3000:]; bad += done.returncode != 0
    (out / f"{n}.txt").write_text(text); print(f"== {n}: {command}: code {done.returncode}, {len(text.splitlines())} lines", flush=True)
for folder in os.environ.get("TALLYKEEP", "").split():  # tables that the scripts wrote beside their input
    for path in sorted(pathlib.Path(folder).glob("*")):
        if path.name.startswith(("tally", "movers", "search-tally")): (out / f"{pathlib.Path(folder).name}-{path.name}").write_bytes(path.read_bytes())
sys.exit(1 if bad else 0)
