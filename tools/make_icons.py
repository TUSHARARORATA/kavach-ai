"""Generates every app icon the install flows need (Android, iOS, desktop).

    python tools/make_icons.py

- icon-192/512.png        : normal icons ("any")
- maskable-192/512.png    : Android adaptive icons - the shield sits inside the 80% safe zone
- apple-touch-icon.png    : iOS home-screen icon (180 px, no transparency)
"""
from PIL import Image, ImageDraw

OUT = "frontend/public"
BG = "#052e2b"


def draw(size: int, scale: float) -> Image.Image:
    """Shield + tick centred on a solid background; `scale` shrinks the artwork (maskable icons need padding)."""
    ic = Image.new("RGB", (size, size), BG)
    d = ImageDraw.Draw(ic)
    s, o = size * scale, size * (1 - scale) / 2
    p = lambda x, y: (o + s * x, o + s * y)
    d.polygon([p(.5, .12), p(.82, .25), p(.78, .58), p(.5, .88), p(.22, .58), p(.18, .25)], fill="#10b981")
    d.line([p(.36, .5), p(.46, .6), p(.66, .38)], fill="white", width=max(2, int(s * .07)), joint="curve")
    return ic


for n in (192, 512):
    draw(n, 1.0).save(f"{OUT}/icon-{n}.png")
    draw(n, 0.72).save(f"{OUT}/maskable-{n}.png")
draw(180, 0.86).save(f"{OUT}/apple-touch-icon.png")
print("icons written")
