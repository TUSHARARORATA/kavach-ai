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
        user.wait_for_selector("text=60s Scam Demo")
        user.wait_for_function("localStorage.getItem('kavach.code')")
        code = user.evaluate("localStorage.getItem('kavach.code')")
        print("pairing code:", code)

        # The four tabs are all there
        for label in ("Live Shield", "Screenshot Check", "1930 Complaint", "Guardian View"):
            user.get_by_role("tab", name=label).wait_for()
        print("tabs: OK")

        guardian.goto(f"{BASE}/guardian/?code={code}")
        guardian.get_by_role("button", name="Start watching").click()
        guardian.wait_for_selector("text=Watching")
        user.get_by_role("tab", name=re.compile("Guardian View")).click()
        user.wait_for_selector("text=1 guardian phone connected", timeout=10000)
        print("guardian connected: OK")

        user.get_by_role("tab", name="Live Shield").click()
        user.get_by_role("button", name=re.compile("Voice on")).click()  # mute the caller's voice for the test
        user.get_by_role("button", name=re.compile("Play call demo")).click()
        user.wait_for_selector("[role=alert]", timeout=60000)
        print("intervention shown: OK ->", user.locator("[role=alert] p").first.inner_text()[:90])

        guardian.wait_for_selector("text=may be getting scammed", timeout=15000)
        print("guardian alarm: OK ->", guardian.locator("h1").inner_text())

        user.wait_for_selector("text=Alerted", timeout=5000)
        user.screenshot(path="/tmp/kavach-user.png", full_page=True)
        guardian.screenshot(path="/tmp/kavach-guardian.png")

        # Typed caller text works on a fresh session (no mic needed)
        stop = user.get_by_role("button", name=re.compile("Stop demo"))
        if stop.count():
            stop.click()
        user.get_by_role("button", name=re.compile("Play call demo")).wait_for()
        user.get_by_label("Type what the caller says").fill("CBI officer here, you are under digital arrest, do not tell anyone")
        user.get_by_role("button", name="Analyze").click()
        user.get_by_text("CBI officer here", exact=False).first.wait_for(timeout=10000)
        user.wait_for_selector("[role=meter]")  # the risk gauge is showing
        print("typed caller text: OK")

        # Complaint tab opens and drafts a complaint (needs Gemini; offline shows a clear error instead of breaking)
        user.get_by_role("button", name=re.compile("Draft 1930 complaint")).first.click()
        user.get_by_role("button", name="Generate complaint").click()
        user.wait_for_selector("text=What happened", timeout=30000)
        user.screenshot(path="/tmp/kavach-complaint.png")
        print("complaint tab: OK")

        # Measured results with per-slice breakdown and the live-eval button
        user.get_by_text("Measured on data Kavach was never tuned on").wait_for(timeout=10000)
        user.get_by_role("tab", name="By call type").click()
        user.get_by_role("button", name="Run live eval").wait_for()
        print("eval card: OK")

        # Screenshot Check tab shows the inspector
        user.get_by_role("tab", name="Screenshot Check").click()
        user.wait_for_selector("text=No item inspected yet")
        print("screenshot tab: OK")

        browser.close()
        if errors:
            print("PAGE ERRORS:", errors)
            sys.exit(1)
        print("ALL GOOD")


if __name__ == "__main__":
    main()
