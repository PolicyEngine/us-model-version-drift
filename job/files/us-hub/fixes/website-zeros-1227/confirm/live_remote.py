"""On a GitHub runner: install the model versions that policyengine-api master pins (13bbd18fd: policyengine-us 2.2.5, policyengine-core 3.43.0) and run cf.py on them."""
import os, pathlib, shutil, subprocess, sys

F, TO = pathlib.Path(__file__).resolve().parent, "/w/live-venv"
want = ["policyengine-us==2.2.5", "policyengine-core==3.43.0"]
uv = shutil.which("uv")
if uv:
    subprocess.run([uv, "venv", "-q", "--python", sys.executable, TO], check=True)
    done = subprocess.run([uv, "pip", "install", "-q", "--python", f"{TO}/bin/python", *want])
else:
    subprocess.run([sys.executable, "-m", "venv", TO], check=True)
    done = subprocess.run([f"{TO}/bin/python", "-m", "pip", "install", "-q", *want])
print("install rc", done.returncode, flush=True)
site = next(pathlib.Path(TO).glob("lib/python*/site-packages"))
root = site / "policyengine_us"
for name in ("tools/social_security/stage1_gate.py", "tools/social_security/data_year_projection.py", "tools/section_911.py", "tools/part_d_lis_payment_inputs.py",
             "variables/gov/states/mt/dhs/tanf/eligibility/mt_tanf_immigration_status_eligible_person.py", "variables/gov/states/oh/odjfs/liheap/oh_liheap.py"):
    p = root / name
    print("FILE", name, "there" if p.exists() else "NOT there", flush=True)
p = root / "variables/gov/states/oh/odjfs/liheap/oh_liheap.py"
if p.exists():
    print("OH asks has_input_or_carry_over:", "has_input_or_carry_over" in p.read_text(), flush=True)
print(subprocess.run([f"{TO}/bin/python", "-I", "-c", "from importlib.metadata import version as v; print({n: v(n) for n in ('policyengine-us', 'policyengine-core')})"], capture_output=True, text=True).stdout, flush=True)
code = f"import runpy, sys\nsys.argv = [{str(F / 'cf_live.py')!r}]\nrunpy.run_path(sys.argv[0], run_name='__main__')"
sys.exit(subprocess.run([f"{TO}/bin/python", "-I", "-B", "-c", code], env={**os.environ}).returncode)
