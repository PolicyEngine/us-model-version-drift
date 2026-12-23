"""Build a view of the unedited checkout: real copies of the files the change touches, links to everything else."""
import os, shutil, subprocess
W = "/w/us-hub/fixes/deeming-speed-1221/ws"
REPO, BASE = f"{W}/repo", f"{W}/deeming-speed-1221-base/ws"
# Every file that differs from the commit, or is new, whichever build step made it.
status = subprocess.run(["git", "-C", REPO, "status", "--porcelain", "-uall"], capture_output=True, text=True, check=True,
                        env=dict(os.environ, GIT_OPTIONAL_LOCKS="0")).stdout
touched = {line[3:] for line in status.splitlines()}
shutil.rmtree(f"{BASE}/repo", ignore_errors=True)  # Links are removed, not followed.
folders = {""}
for path in touched:
    while path := os.path.dirname(path):
        folders.add(path)
os.makedirs(f"{BASE}/out", exist_ok=True)
os.makedirs(f"{BASE}/tmp", exist_ok=True)
links = copies = 0
for folder in sorted(folders):
    target = os.path.join(BASE, "repo", folder)
    os.makedirs(target, exist_ok=True)
    for name in os.listdir(os.path.join(REPO, folder)):
        path = os.path.join(folder, name)
        if path in folders or name in (".git", "__pycache__"):
            continue
        if path in touched:
            tracked = subprocess.run(["git", "-C", REPO, "show", f"HEAD:{path}"], capture_output=True, env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"))
            if tracked.returncode == 0:
                open(os.path.join(target, name), "wb").write(tracked.stdout)
                copies += 1
            continue
        os.symlink(os.path.join(REPO, path), os.path.join(target, name))
        links += 1
print("links", links, "copies", copies, "folders", len(folders))
