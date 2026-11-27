"""Record the real Kavach app for the demo video (no mock-ups).

    demo/.venv/bin/python demo/capture.py [base_url]      # default: the live Cloud Run URL

Two browser windows run at the same time, like in real life:
  laptop = the person being protected (1440x900, retina)
  phone  = the family guardian (iPhone-sized, 390x844)

Frames come from Chrome's screencast (sharp JPEGs with timestamps) and are saved to demo/work/cap/<clip>/.
Each clip also stores "markers" (e.g. the moment the warning appeared) so build.py can line the voice-over up.
"""
import base64
import json
import os
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://kavach-ai-3ea7mvx7oq-el.a.run.app"
OUT = Path(__file__).parent / "work" / "cap"
ONLY = set(filter(None, os.getenv("ONLY", "").split(",")))  # e.g. ONLY=check,eval re-records just those clips


def want(clip: str) -> bool:
    return not ONLY or clip in ONLY


class Recorder:
    def __init__(self, page: Page, max_w: int, max_h: int):
        self.page, self.max_w, self.max_h = page, max_w, max_h
        self.cdp = page.context.new_cdp_session(page)
        self.cdp.on("Page.screencastFrame", self._frame)
        self.clip: Path | None = None

    def _frame(self, ev: dict) -> None:
        self.cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})
        if not self.clip:
            return
        name = f"{len(self.index):05d}.jpg"
        (self.clip / name).write_bytes(base64.b64decode(ev["data"]))
        self.index.append([time.time(), name])  # same clock as the markers

    def start(self, clip: str) -> None:
        self.clip = OUT / clip
        self.clip.mkdir(parents=True, exist_ok=True)
        for f in self.clip.glob("*.jpg"):
            f.unlink()
        self.index, self.markers, self.t0 = [], {}, time.time()
        self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 88, "maxWidth": self.max_w, "maxHeight": self.max_h, "everyNthFrame": 1})
        self.page.wait_for_timeout(300)
        self.mark("start")

    def mark(self, name: str) -> None:
        self.markers[name] = time.time()

    def stop(self) -> None:
        self.page.wait_for_timeout(200)
        self.mark("end")
        self.cdp.send("Page.stopScreencast")
        (self.clip / "index.json").write_text(json.dumps({"frames": self.index, "markers": self.markers}, indent=0))
        print(f"  saved {self.clip.name}: {len(self.index)} frames, {self.markers['end'] - self.markers['start']:.1f}s")
        self.clip = None


def smooth_scroll(page: Page, dy: int, steps: int = 30, pause: int = 25) -> None:
    for _ in range(steps):
        page.mouse.wheel(0, dy / steps)
        page.wait_for_timeout(pause)


def cooldown(page: Page, seconds: int = 45) -> None:
    """Free-tier Gemini keys allow only a few calls per minute; rest between clips (not recorded)."""
    print(f"  cooldown {seconds}s")
    page.wait_for_timeout(seconds * 1000)


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        laptop_ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
        iphone = {k: v for k, v in p.devices["iPhone 14 Pro"].items() if k != "default_browser_type"}
        phone_ctx = browser.new_context(**iphone)
        laptop, phone = laptop_ctx.new_page(), phone_ctx.new_page()
        lap, ph = Recorder(laptop, 1920, 1200), Recorder(phone, 780, 1688)

        laptop.goto(BASE)
        laptop.wait_for_selector("text=60s Scam Demo")
        laptop.wait_for_function("localStorage.getItem('kavach.code')")
        code = laptop.evaluate("localStorage.getItem('kavach.code')")
        laptop.wait_for_timeout(1500)
        if want("hero"):
            print("hero")
            lap.start("hero")
            laptop.wait_for_timeout(2500)
            smooth_scroll(laptop, 420, 40)
            laptop.wait_for_timeout(1200)
            smooth_scroll(laptop, -420, 30)
            laptop.wait_for_timeout(800)
            lap.stop()

        if want("shield"):
            print("pair guardian")
            phone.goto(f"{BASE}/guardian/?code={code}")
            phone.get_by_role("button", name="Start watching").wait_for()
            ph.start("pair")
            phone.wait_for_timeout(1200)
            phone.get_by_role("button", name="Start watching").click()
            phone.wait_for_selector("text=Watching")
            ph.mark("watching")
            phone.wait_for_timeout(2000)
            ph.stop()

        if want("shield"):
            print("live shield")
            laptop.get_by_role("tab", name="Live Shield").click()
            laptop.get_by_role("button", name=re.compile("Voice on")).click()  # headless has no speakers anyway
            laptop.wait_for_timeout(500)
            lap.start("shield")
            ph.start("alarm")
            laptop.wait_for_timeout(800)
            laptop.get_by_role("button", name=re.compile("Play call demo")).click()
            lap.mark("play")
            laptop.wait_for_function("Number(document.querySelector('[role=meter]')?.getAttribute('aria-valuenow')) > 0", timeout=60000)
            lap.mark("gauge")
            laptop.wait_for_selector("text=/Warned .* after the last sentence/", timeout=90000)
            lap.mark("alert")
            phone.wait_for_selector("text=may be getting scammed", timeout=30000)
            ph.mark("alarm")
            lap.mark("alarm")
            laptop.wait_for_timeout(4500)
            smooth_scroll(laptop, 520, 40)
            lap.mark("why")
            try:
                laptop.get_by_text(re.compile("Google Search", re.I)).first.wait_for(timeout=15000)
            except Exception:
                pass
            laptop.wait_for_timeout(4000)
            smooth_scroll(laptop, 520, 40)
            lap.mark("steps")
            laptop.wait_for_timeout(3500)
            smooth_scroll(laptop, -1040, 40)
            laptop.wait_for_timeout(800)
            ph.stop()
            lap.stop()

        if want("check"):
            print("screenshot check")
            stop = laptop.get_by_role("button", name=re.compile("Stop demo"))
            if stop.count():
                stop.click()
            cooldown(laptop)
            laptop.get_by_role("tab", name="Screenshot Check").click()
            laptop.wait_for_selector("text=No item inspected yet")
            lap.start("check")
            laptop.wait_for_timeout(1500)
            laptop.get_by_role("button", name=re.compile("Fake CBI arrest warrant")).click()
            lap.mark("clicked")
            laptop.wait_for_selector("text=Gemini is examining it", timeout=30000)
            laptop.wait_for_selector("text=Gemini is examining it", state="detached", timeout=90000)
            lap.mark("verdict")
            laptop.wait_for_timeout(3500)
            smooth_scroll(laptop, 420, 30)
            laptop.wait_for_timeout(3500)
            smooth_scroll(laptop, -420, 20)
            laptop.wait_for_timeout(600)
            lap.stop()

        if want("complaint"):
            print("complaint")
            cooldown(laptop, 30)
            laptop.get_by_role("tab", name="1930 Complaint").click()
            laptop.wait_for_timeout(800)
            lap.start("complaint")
            laptop.wait_for_timeout(1200)
            laptop.get_by_role("button", name="Generate complaint").click()
            lap.mark("clicked")
            laptop.wait_for_selector("text=What happened", timeout=60000)
            lap.mark("draft")
            laptop.wait_for_timeout(2500)
            smooth_scroll(laptop, 700, 60, 30)
            laptop.wait_for_timeout(2500)
            lap.stop()

        if want("eval"):
            print("eval")
            cooldown(laptop, 30)
            card = laptop.get_by_text("Measured on data Kavach was never tuned on")
            card.scroll_into_view_if_needed()
            laptop.evaluate("window.scrollBy(0, -90)")
            laptop.wait_for_timeout(800)
            lap.start("eval")
            laptop.wait_for_timeout(3000)
            laptop.get_by_role("tab", name="By call type").click()
            lap.mark("bytype")
            laptop.wait_for_timeout(2500)
            laptop.get_by_role("tab", name="Playbook vs unseen").click()
            lap.mark("unseen")
            laptop.wait_for_timeout(2500)
            laptop.get_by_role("tab", name="By language").click()
            laptop.wait_for_timeout(800)
            smooth_scroll(laptop, 420, 30)
            laptop.get_by_role("button", name="Run live eval").click()
            lap.mark("run")
            laptop.wait_for_selector("text=correct in", timeout=120000)
            lap.mark("done")
            laptop.wait_for_timeout(800)
            smooth_scroll(laptop, 360, 40)
            laptop.wait_for_timeout(4000)
            lap.stop()

        if want("mobile"):
            print("mobile app + install")
            phone.goto(BASE)
            phone.wait_for_selector("text=60s Scam Demo")
            phone.wait_for_timeout(1000)
            ph.start("mobile")
            phone.wait_for_timeout(2000)
            smooth_scroll(phone, 600, 40)
            phone.wait_for_timeout(1200)
            smooth_scroll(phone, -600, 30)
            phone.get_by_role("button", name=re.compile("Install", re.I)).first.click()
            ph.mark("install")
            phone.wait_for_timeout(3500)
            ph.stop()

        if want("eval"):
            laptop.get_by_role("tab", name="1930 Complaint").click()
            laptop.screenshot(path=str(OUT / "eval_full.png"), full_page=True)
        browser.close()
        print("done ->", OUT)


if __name__ == "__main__":
    main()
