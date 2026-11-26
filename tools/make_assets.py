"""One-off: generates sample scam screenshots + app icons (all fictional, for the demo)."""
from PIL import Image, ImageDraw, ImageFont

FONT = "/System/Library/Fonts/Helvetica.ttc"
f = lambda s: ImageFont.truetype(FONT, s)
OUT = "frontend/public"

# 1) Fake UPI "refund" collect request
img = Image.new("RGB", (720, 1280), "#f4f6fb")
d = ImageDraw.Draw(img)
d.rectangle([0, 0, 720, 140], fill="#5f259f")
d.text((40, 52), "PhonePe  -  Payment request", font=f(40), fill="white")
d.rounded_rectangle([40, 190, 680, 760], radius=28, fill="white")
d.text((80, 230), "REFUND-DESK-CARE@ybl", font=f(34), fill="#111")
d.text((80, 285), "is requesting money from you", font=f(28), fill="#666")
d.text((80, 380), "Rs 4,999.00", font=f(84), fill="#111")
d.rounded_rectangle([80, 520, 640, 640], radius=16, fill="#fff4e5")
d.text((100, 538), "Note: Approve to RECEIVE your refund", font=f(27), fill="#b45309")
d.text((100, 585), "Enter UPI PIN to receive. Expires in 5 min", font=f(27), fill="#b45309")
d.rounded_rectangle([80, 820, 640, 930], radius=55, fill="#5f259f")
d.text((235, 852), "APPROVE", font=f(48), fill="white")
d.text((260, 990), "Decline", font=f(34), fill="#5f259f")
img.save(f"{OUT}/samples/upi-collect-request.png")

# 2) Fake CBI notice over WhatsApp
img = Image.new("RGB", (720, 1280), "#e5ddd5")
d = ImageDraw.Draw(img)
d.rectangle([0, 0, 720, 130], fill="#075e54")
d.text((40, 40), "+91 70xxx xx912  (Unknown)", font=f(36), fill="white")
d.rounded_rectangle([30, 170, 690, 1010], radius=24, fill="white")
lines = [
    ("CENTRAL BUREAU OF INVESTIGATION", 30, "#b91c1c"),
    ("FINAL NOTICE - ARREST WARRANT", 30, "#b91c1c"),
    ("", 20, "#000"),
    ("Your Aadhaar is linked to a money-laundering", 26, "#111"),
    ("case (FIR 4471/2026). You are under DIGITAL", 26, "#111"),
    ("ARREST. Do not inform anyone. Join video", 26, "#111"),
    ("call on Skype immediately.", 26, "#111"),
    ("", 20, "#000"),
    ("To close the case, transfer Rs 1,20,000 to the", 26, "#111"),
    ("RBI SAFE VERIFICATION ACCOUNT within 2 hours:", 26, "#111"),
    ("A/c 5010xxxx7788  IFSC UTIB0001234", 26, "#111"),
    ("", 20, "#000"),
    ("Failure will result in immediate arrest.", 26, "#b91c1c"),
]
y = 200
for text, size, color in lines:
    d.text((60, y), text, font=f(size), fill=color)
    y += size + 22
img.save(f"{OUT}/samples/fake-cbi-notice.png")

# 3) App icons
for size in (192, 512):
    ic = Image.new("RGB", (size, size), "#052e2b")
    dd = ImageDraw.Draw(ic)
    s = size
    shield = [(s*.5, s*.12), (s*.82, s*.25), (s*.78, s*.58), (s*.5, s*.88), (s*.22, s*.58), (s*.18, s*.25)]
    dd.polygon(shield, fill="#10b981")
    dd.line([(s*.36, s*.5), (s*.46, s*.6), (s*.66, s*.38)], fill="white", width=int(s*.07), joint="curve")
    ic.save(f"{OUT}/icon-{size}.png")
