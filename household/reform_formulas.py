# Reading only: which plain inputs of the US model get a formula from a structural reform, at one commit.
import re, subprocess, sys
G = "fixes/cloud-1129/runs/lane-rev/pe-us.git"; C = "01235fbe"
def git(*a): return subprocess.run(["git", "--git-dir=" + G, *a], capture_output=True, text=True, check=True).stdout
def classes(folder):
    import tarfile, io
    raw = subprocess.run(["git", "--git-dir=" + G, "archive", C, folder], capture_output=True, check=True).stdout
    tar = tarfile.open(fileobj=io.BytesIO(raw))
    return {m.name: tar.extractfile(m).read().decode() for m in tar if m.name.endswith(".py")}
CL = re.compile(r"^([ \t]*)class (\w+)\((?:\w+\.)?(\w*Variable\w*)\):\n((?:\1[ \t]+.*\n|[ \t]*\n)*)", re.M)
def parse(files):
    d = {}
    for path, text in files.items():
        for m in CL.finditer(text):
            body = m.group(4)
            has = bool(re.search(r"^\s*def formula|^\s*(adds|subtracts)\s*=|^\s*formula\w*\s*=", body, re.M))
            d.setdefault(m.group(2), []).append((path, has))
    return d
base = parse(classes("policyengine_us/variables")); ref = parse(classes("policyengine_us/reforms"))
print(len(base), "variables,", len(ref), "in reforms")
plain = {n for n, v in base.items() if not any(h for _, h in v)}
print(len(plain), "plain inputs")
for n in sorted(ref):
    if n in plain:
        print(n, [p + (" formula" if h else " no formula") for p, h in ref[n]], base[n][0][0])
