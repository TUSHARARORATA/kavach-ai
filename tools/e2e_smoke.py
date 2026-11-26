"""End-to-end smoke test in real (headless) Chromium with TWO browser windows:
  window A = the protected user, window B = the family guardian's phone.

    python tools/e2e_smoke.py [base_url]

Works with or without a Gemini key (without one, the app runs in offline-rules mode).
Screenshots are saved to /tmp/kavach-*.png
"""
import re
import sys

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080"


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        user_ctx = browser.new_context(viewport={"width": 1300, "height": 1500})
        guardian_ctx = browser.new_context(viewport={"width": 390, "height": 800})
        user, guardian = user_ctx.new_page(), guardian_ctx.new_page()
        errors: list[str] = []
        for pg in (user, guardian):
            pg.on("pageerror", lambda e: errors.append(str(e)))

        user.goto(BASE)
        user.wait_for_selector("text=Family guardian")
        user.wait_for_function("localStorage.getItem('kavach.code')")
        code = user.evaluate("localStorage.getItem('kavach.code')")
        print("pairing code:", code)

        guardian.goto(f"{BASE}/guardian/?code={code}")
        guardian.get_by_role("button", name="Start watching").click()
        guardian.wait_for_selector("text=Watching")
        user.wait_for_selector("text=1 guardian phone connected", timeout=10000)
        print("guardian connected: OK")

        user.get_by_label("Play the caller's voice aloud").uncheck()
        user.get_by_role("button", name=re.compile("Play demo call")).click()
        user.wait_for_selector("[role=alert]", timeout=60000)
        print("intervention shown: OK ->", user.locator("[role=alert] p").first.inner_text()[:90])

        guardian.wait_for_selector("text=may be getting scammed", timeout=15000)
        print("guardian alarm: OK ->", guardian.locator("h1").inner_text())

        user.wait_for_selector("text=Alerted", timeout=5000)
        user.screenshot(path="/tmp/kavach-user.png", full_page=True)
        guardian.screenshot(path="/tmp/kavach-guardian.png")

        # Complaint modal opens (generating needs Gemini; offline shows a clear error instead of breaking)
        user.get_by_role("button", name=re.compile("Draft 1930 complaint")).click()
        user.wait_for_selector("text=complaint")
        user.get_by_role("button", name="Generate complaint").click()
        user.wait_for_selector("text=Gemini", timeout=15000)
        user.screenshot(path="/tmp/kavach-complaint.png")
        print("complaint modal: OK")

        browser.close()
        if errors:
            print("PAGE ERRORS:", errors)
            sys.exit(1)
        print("ALL GOOD")


if __name__ == "__main__":
    main()
