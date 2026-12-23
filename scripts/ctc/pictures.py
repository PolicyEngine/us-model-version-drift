import sys, time, urllib.request
from playwright.sync_api import sync_playwright
out = sys.argv[1]; base = None
for _ in range(60):
    for path in ("/us/salternative", "/"):
        try:
            if urllib.request.urlopen("http://localhost:3123" + path).status == 200: base = "http://localhost:3123" + path; break
        except Exception: pass
    if base: break
    time.sleep(1)
print("page", base)
with sync_playwright() as p:
    b = p.chromium.launch(); lines = []
    for name, w, h, tail in (("phone", 375, 812, ""), ("desktop", 1280, 900, ""), ("phone-policy", 375, 812, "?baseline=Current+Policy")):
        page = b.new_page(viewport={"width": w, "height": h}); errors = []; page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base + tail); page.get_by_text("This policy would").wait_for(timeout=30000); page.wait_for_timeout(1500)
        page.screenshot(path=f"{out}/{name}.png", full_page=True)
        lines += [f"== {name} {page.url} errors {errors} title {page.title()}", page.inner_text("main") if page.locator("main").count() else page.inner_text("body")]
    page = b.new_page(viewport={"width": 1280, "height": 900}); page.goto(base); page.get_by_text("This policy would").wait_for(timeout=30000)
    page.get_by_label("Repeal SALT deduction").check(); page.wait_for_timeout(800); lines += ["== repeal", page.get_by_text("This policy would").inner_text(), page.get_by_text("Policy:").first.inner_text()]
    open(f"{out}/text.txt", "w").write("\n".join(lines)); print("\n".join(lines))
