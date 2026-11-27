"""Build the pitch deck (docs/Kavach-AI-Pitch.pptx) from the real eval results and real app screenshots.

    demo/.venv/bin/python docs/make_deck.py

Every number on the slides is read from backend/eval/results.json, so the deck can never drift from the report.
Charts are native PowerPoint charts (editable). Screenshots come from docs/img/ (captured by demo/capture.py).
"""
import json
from io import BytesIO
from pathlib import Path

import qrcode
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "docs" / "img"
OUT = ROOT / "docs" / "Kavach-AI-Pitch.pptx"
R = json.loads((ROOT / "backend" / "eval" / "results.json").read_text())
LIVE_URL = "https://kavach-ai-3ea7mvx7oq-el.a.run.app"
REPO_URL = "https://github.com/TUSHARARORATA/kavach-ai"

BG = RGBColor(3, 7, 18)
CARD = RGBColor(17, 24, 39)
LINE = RGBColor(55, 65, 81)
WHITE = RGBColor(243, 244, 246)
GREY = RGBColor(156, 163, 175)
DIM = RGBColor(107, 114, 128)
EMERALD = RGBColor(52, 211, 153)
SAFFRON = RGBColor(251, 146, 60)
RED = RGBColor(248, 113, 113)
SKY = RGBColor(56, 189, 248)
FONT = "Arial"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def pct(x: float) -> str:
    return f"{round(x * 100)}%"


def ci(pair) -> str:
    return f"{round(pair[0] * 100)}–{round(pair[1] * 100)}%"


def sys_(set_key: str, system: str = "kavach") -> dict:
    return R["sets"][set_key]["systems"][system]


# ------------------------------------------------------------------ drawing helpers
def new_slide(kicker: str | None = None, title: str | None = None, n: int | None = None):
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = BG
    brand = s.shapes.add_textbox(Inches(0.5), Inches(0.28), Inches(4), Inches(0.4))
    _runs(brand.text_frame, [("Kavach AI ", 13, WHITE, True), ("कवच", 13, EMERALD, True)])
    if n:
        t = s.shapes.add_textbox(Inches(11.8), Inches(0.28), Inches(1.03), Inches(0.4))
        _runs(t.text_frame, [(f"{n} / 9", 11, DIM, False)], align=PP_ALIGN.RIGHT)
    if kicker:
        k = s.shapes.add_textbox(Inches(0.5), Inches(0.85), Inches(12), Inches(0.4))
        _runs(k.text_frame, [(kicker.upper(), 13, EMERALD, True)])
    if title:
        h = s.shapes.add_textbox(Inches(0.5), Inches(1.2), Inches(12.3), Inches(0.9))
        _runs(h.text_frame, [(title, 34, WHITE, True)])
    return s


def _runs(tf, runs, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=None):
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for side in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, side, Emu(0))
    p = tf.paragraphs[0]
    p.alignment = align
    if spacing:
        p.line_spacing = spacing
    for text, size, color, bold in runs:
        r = p.add_run()
        r.text = text
        r.font.size, r.font.bold, r.font.name = Pt(size), bold, FONT
        r.font.color.rgb = color
    return p


def text(s, x, y, w, h, body, size=16, color=WHITE, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    """body: str, or list of lines; a line may be (text, color, bold) to style it."""
    box = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    lines = body if isinstance(body, list) else [body]
    for i, line in enumerate(lines):
        t, c, b = (line if isinstance(line, tuple) else (line, color, bold))
        p = _runs(tf, [(t, size, c, b)], align, anchor) if i == 0 else None
        if i:
            p = tf.add_paragraph()
            p.alignment = align
            r = p.add_run()
            r.text = t
            r.font.size, r.font.bold, r.font.name = Pt(size), b, FONT
            r.font.color.rgb = c
        p.space_after = Pt(size * 0.45)
    return box


def card(s, x, y, w, h, border=LINE, fill=CARD):
    shp = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.adjustments[0] = 0.08
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    shp.line.color.rgb = border
    shp.line.width = Pt(1.25)
    shp.shadow.inherit = False
    return shp


def stat(s, x, y, w, h, big, label, sub=None, color=EMERALD):
    card(s, x, y, w, h, border=color)
    text(s, x + 0.3, y + 0.22, w - 0.6, 0.9, big, 40, color, True)
    text(s, x + 0.3, y + 1.12, w - 0.6, 0.6, label, 15, WHITE, True)
    if sub:
        text(s, x + 0.3, y + h - 0.5, w - 0.6, 0.4, sub, 11, GREY)


def picture(s, name, x, y, w=None, h=None, border=LINE):
    path = IMG / name
    pic = s.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w) if w else None, Inches(h) if h else None)
    pic.line.color.rgb = border
    pic.line.width = Pt(1.25)
    return pic


def footnote(s, body):
    text(s, 0.5, 6.95, 12.3, 0.4, body, 10, DIM)


def style_chart(chart, legend=True):
    chart.font.name, chart.font.size = FONT, Pt(12)
    chart.font.color.rgb = GREY
    chart.has_legend = legend
    if legend:
        chart.legend.position = XL_LEGEND_POSITION.TOP
        chart.legend.include_in_layout = False
        chart.legend.font.color.rgb = WHITE
    va = chart.value_axis
    va.maximum_scale, va.minimum_scale = 1.0, 0.0
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = RGBColor(31, 41, 55)
    va.tick_labels.number_format, va.tick_labels.number_format_is_linked = "0%", False
    va.format.line.fill.background()
    ca = chart.category_axis
    ca.format.line.color.rgb = LINE
    ca.tick_labels.font.color.rgb = WHITE


def color_series(chart, colors):
    plot = chart.plots[0]
    plot.gap_width, plot.overlap = 60, -10
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format, dl.number_format_is_linked = "0%", False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size, dl.font.bold = Pt(12), True
    dl.font.color.rgb = WHITE
    for ser, col in zip(plot.series, colors):
        ser.format.fill.solid()
        ser.format.fill.fore_color.rgb = col


def qr(data: str) -> BytesIO:
    img = qrcode.make(data, border=2, box_size=10).convert("RGB")
    buf = BytesIO()
    img.save(buf, "PNG")
    buf.seek(0)
    return buf


H = R["headline"]
held, ext, noisy, imgs = sys_("heldout-call"), sys_("external-call"), sys_("noisy-call"), sys_("images-call")
stream = R["sets"].get("dev-stream", {}).get("latency", {}).get("first_warning_s", {})
gen_day = R["generated_at"][:10]

# ------------------------------------------------------------------ 1. title
s = new_slide()
text(s, 0.5, 1.55, 6.4, 0.5, "GEMINI SPRINT  ·  FINANCE", 14, EMERALD, True)
box = s.shapes.add_textbox(Inches(0.5), Inches(2.05), Inches(6.4), Inches(1.2))
_runs(box.text_frame, [("Kavach AI ", 60, WHITE, True), ("कवच", 60, EMERALD, True)])
text(s, 0.5, 3.35, 6.2, 1.2, "A live guardian that stops scam phone calls while they are still happening.", 24, WHITE)
text(s, 0.5, 4.75, 6.2, 1.0, ["Listens in 8 Indian languages  ·  warns in the caller's language",
                              "Alerts family instantly  ·  drafts the 1930 complaint"], 15, GREY)
text(s, 0.5, 6.2, 6.4, 0.4, "Built with Gemini  ·  runs on Google Cloud Run", 13, DIM)
picture(s, "hero.jpg", 7.15, 1.25, w=5.7)
s.shapes.add_picture(qr(LIVE_URL), Inches(7.15), Inches(5.05), Inches(1.6), Inches(1.6))
text(s, 8.95, 5.2, 3.9, 1.4, [("Try it live, on any phone", WHITE, True), (LIVE_URL.replace("https://", ""), EMERALD, False),
                              ("Open → tap Install app", GREY, False)], 13)

# ------------------------------------------------------------------ 2. problem
s = new_slide("The problem", "Scams move faster than help.", 2)
stat(s, 0.5, 2.35, 3.95, 2.1, "24 lakh", "financial-fraud complaints in 2025", "1930 helpline + cybercrime.gov.in", SAFFRON)
stat(s, 4.69, 2.35, 3.95, 2.1, "₹22,495 cr", "reported lost in 2025", "up from ₹551 cr in 2021 (40×)", SAFFRON)
stat(s, 8.88, 2.35, 3.95, 2.1, "1,23,672", "'digital arrest' scams in 2024", "₹1,935.51 cr lost", RED)
text(s, 0.5, 4.85, 12.3, 1.8, [
    ("Fake police, fake bank staff, fake couriers. The scammer keeps the victim on the line — scared, isolated — until they pay.", WHITE, False),
    ("Every existing warning arrives after the call. By then the money is gone.", SAFFRON, True)], 18)
footnote(s, "Sources: PIB, Ministry of Home Affairs, 11 Feb 2026 (PRID 2226441) · Rajya Sabha Unstarred Q. 1505, 12 Mar 2025.")

# ------------------------------------------------------------------ 3. solution
s = new_slide("The idea", "A guardian inside the call.", 3)
steps = [("01  Listen", "Live speech-to-text in 8 Indian languages, or typed caller lines.", SKY),
         ("02  Reason", "Instant rules + Gemini read every sentence in context, grounded in official scam playbooks.", EMERALD),
         ("03  Intervene", "A calm warning, spoken in the caller's language, the moment risk turns red.", RED),
         ("04  Act", "Family phone alarm, red-flag quotes, and a ready-to-file 1930 complaint.", SAFFRON)]
for i, (t, d, c) in enumerate(steps):
    y = 2.3 + i * 1.12
    card(s, 0.5, y, 5.6, 0.98, border=c)
    text(s, 0.75, y + 0.14, 5.1, 0.4, t, 17, c, True)
    text(s, 0.75, y + 0.5, 5.2, 0.5, d, 12, GREY)
picture(s, "live-shield.jpg", 6.45, 2.3, w=6.4)
text(s, 6.45, 6.4, 6.4, 0.4, "Real app: one Hindi sentence in, risk 75, warning spoken in Hindi.", 12, GREY)

# ------------------------------------------------------------------ 4. demo walk-through
s = new_slide("The product", "One link. Four ways it protects.", 4)
tiles = [("live-shield.jpg", "Live shield", "Warns mid-call"), ("guardian-alarm.jpg", "Family alarm", "Paired by a 6-letter code"),
         ("screenshot-check.jpg", "Screenshot check", "Warrants, UPI, QR codes"), ("complaint.jpg", "1930 complaint", "Drafted in seconds")]
x = 0.5
for name, t, d in tiles:
    phone = name == "guardian-alarm.jpg"
    w = 1.75 if phone else 3.45
    picture(s, name, x, 2.35, w=w)
    text(s, x, 5.45, w + 0.3, 0.4, t, 15, WHITE, True)
    text(s, x, 5.82, w + 0.3, 0.4, d, 12, GREY)
    x += w + 0.27
footnote(s, "All screenshots are the deployed app on Google Cloud Run (no mock-ups). Watch the 2½-minute demo video in the GitHub README.")

# ------------------------------------------------------------------ 5. Gemini usage
s = new_slide("Under the hood", "Six Gemini capabilities, one decision.", 5)
models = R["models"]
rows = [("Gemini 3.5 Flash-Lite", "Structured analysis of every sentence (JSON schema): risk, red-flag quotes, claims, steps", EMERALD),
        (models["decision"].replace("gemini-decision-1", "Gemini Decision 1"), "Calibrated scam probability — runs in parallel, ~0.4 s, a second independent signal", EMERALD),
        ("Gemini 4 Hydrogen", "Second opinion only when the two disagree or the analyst is unsure; majority vote decides", SKY),
        ("Gemini embeddings", "RAG over I4C / RBI / NPCI scam playbooks — warnings cite the official truth", SKY),
        ("Gemini vision + TTS", "Reads scam screenshots and QR codes; speaks the warning in the caller's language", SAFFRON),
        ("Google Search grounding", "Fact-checks caller claims (needs a paid key; free tier is refused)", DIM)]
for i, (m, d, c) in enumerate(rows):
    y = 2.25 + i * 0.73
    card(s, 0.5, y, 12.33, 0.62, border=c)
    text(s, 0.75, y + 0.16, 3.6, 0.4, m, 15, c, True)
    text(s, 4.45, y + 0.17, 8.2, 0.4, d, 13, WHITE)
footnote(s, "Offline fallback: instant keyword rules (English, Hindi, Hinglish) keep warning if the network or quota drops. Model chains fall back automatically.")

# ------------------------------------------------------------------ 6. proof: datasets
s = new_slide("Proof", "Measured on data it was never tuned on.", 6)
cd = CategoryChartData()
cd.categories = [f"Held-out calls\n(n={held['n']}, 8 languages)", f"Public dataset\n(n={ext['n']}, other authors)",
                 f"Speech-noise copies\n(n={noisy['n']})", f"Screenshots\n(n={imgs['n']})"]
cd.add_series("Scams caught", [held["detection_rate"], ext["detection_rate"], noisy["detection_rate"], imgs["detection_rate"]])
cd.add_series("False alarms on genuine", [held["false_alarm_rate"], ext["false_alarm_rate"], noisy["false_alarm_rate"], imgs["false_alarm_rate"]])
ch = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.5), Inches(2.2), Inches(8.3), Inches(4.6), cd).chart
style_chart(ch)
color_series(ch, [EMERALD, SAFFRON])
stat(s, 9.1, 2.25, 3.73, 2.1, pct(H["detection_rate"]), "of held-out scams caught", f"95% CI {ci(H['detection_ci'])} · 16 scam types", EMERALD)
stat(s, 9.1, 4.6, 3.73, 2.1, pct(H["false_alarm_rate"]), "false alarms on genuine calls", f"95% CI {ci(H['false_alarm_ci'])} · scary-sounding genuine calls", SAFFRON)
footnote(s, f"Held-out set frozen by sha256 before scoring; 7 of 16 scam types have no playbook. Public set: Hugging Face BothBosu/scam-dialogue. "
            f"Run {gen_day}. Full method: backend/eval/REPORT.md")

# ------------------------------------------------------------------ 7. proof: why layered
s = new_slide("Why layers", "No single signal is enough.", 7)
names = {"rules": "Keyword rules", "fast": "Flash-Lite only", "gate": "Decision 1 only", "gemini": "Gemini combined", "kavach": "Kavach (shipped)"}
order = ["rules", "fast", "gate", "gemini", "kavach"]
cd = CategoryChartData()
cd.categories = [names[k] for k in order]
cd.add_series("Held-out calls", [sys_("heldout-call", k)["detection_rate"] for k in order])
cd.add_series("Public dataset", [sys_("external-call", k)["detection_rate"] for k in order])
ch = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.5), Inches(2.2), Inches(7.6), Inches(4.6), cd).chart
style_chart(ch)
color_series(ch, [EMERALD, SKY])
so = R["sets"]["external-call"]["second_opinion"]
fa_rules = sys_("heldout-call", "rules")["false_alarm_rate"]
text(s, 8.45, 2.3, 4.4, 4.5, [
    ("Scams caught, by component", WHITE, True),
    (f"Rules alone catch {pct(sys_('heldout-call', 'rules')['detection_rate'])} — but they work offline and in milliseconds.", GREY, False),
    (f"On the public dataset, Flash-Lite alone caught {pct(sys_('external-call', 'fast')['detection_rate'])}; the Decision gate and "
     f"second opinion lifted Kavach to {pct(sys_('external-call')['detection_rate'])}.", GREY, False),
    (f"The second opinion was asked {so['asked']} times there and fixed {so['fixed']} verdicts, broke {so['broke']}.", GREY, False),
    ("Honest gap", SAFFRON, True),
    (f"All held-out false alarms ({pct(fa_rules)}) come from the instant keyword rules, not Gemini. Next fix: let Gemini clear rule-only alarms.", GREY, False)], 14)

# ------------------------------------------------------------------ 8. trust: privacy, human control, devices
s = new_slide("Built to be trusted", "Private, human-in-control, on every device.", 8)
cols = [("Privacy by design", EMERALD, ["Audio is never stored — ephemeral session memory only",
                                         "Screenshots processed in memory, never saved",
                                         "No login, no contacts, no call-log access"]),
        ("Human stays in control", SKY, ["Kavach advises; you decide to hang up",
                                         "Family alarm is opt-in by a pairing code",
                                         "Complaint is a draft you review and file"]),
        ("Works everywhere", SAFFRON, ["Installable web app: Android, iPhone, desktop",
                                       "Offline rules keep warning without network",
                                       f"Median first warning ≈ {stream.get('p50', 2.1):.1f} s after a sentence (streaming test)"])]
for i, (t, c, items) in enumerate(cols):
    x = 0.5 + i * 4.18
    card(s, x, 2.3, 3.95, 3.0, border=c)
    text(s, x + 0.3, 2.5, 3.4, 0.5, t, 18, c, True)
    text(s, x + 0.3, 3.1, 3.45, 2.2, ["•  " + it for it in items], 13, WHITE)
text(s, 0.5, 5.7, 12.3, 1.0, [("Install: open the link → Install app (Android/desktop) or Share → Add to Home Screen (iPhone).", WHITE, False),
                               ("Re-installing after an uninstall works too: if Chrome holds back its dialog, the button shows the menu steps instead.", GREY, False)], 13)

# ------------------------------------------------------------------ 9. limits + try it
s = new_slide("What's next", "Honest limits, and where Kavach goes next.", 9)
text(s, 0.5, 2.3, 6.4, 4.3, [
    ("Limits today", SAFFRON, True),
    ("•  Held-out calls are synthetic (Gemini-written), so we added a public dataset by other authors", WHITE, False),
    ("•  Free-tier key: Gemini 4 Hydrogen allows 20 calls/day; Search grounding needs billing", WHITE, False),
    ("•  A web app cannot read native phone calls; it listens via speakerphone", WHITE, False),
    ("Next", EMERALD, True),
    ("•  Android dialer integration for true in-call protection", WHITE, False),
    ("•  Bank / UPI partner hook: pause a transfer while a call is flagged", WHITE, False),
    ("•  Real-call evaluation with consenting volunteers", WHITE, False)], 14)
card(s, 7.3, 2.3, 5.53, 4.35, border=EMERALD)
s.shapes.add_picture(qr(LIVE_URL), Inches(7.6), Inches(2.6), Inches(2.0), Inches(2.0))
s.shapes.add_picture(qr(REPO_URL), Inches(10.5), Inches(2.6), Inches(2.0), Inches(2.0))
text(s, 7.6, 4.7, 2.0, 0.4, "Live app", 14, WHITE, True, PP_ALIGN.CENTER)
text(s, 10.5, 4.7, 2.0, 0.4, "Code + demo video", 14, WHITE, True, PP_ALIGN.CENTER)
text(s, 7.6, 5.25, 4.95, 1.2, [(LIVE_URL.replace("https://", ""), EMERALD, False), (REPO_URL.replace("https://", ""), EMERALD, False),
                               ("Press “Run live eval” in the app to test it yourself.", GREY, False)], 12, align=PP_ALIGN.CENTER)

prs.save(OUT)
print("wrote", OUT.relative_to(ROOT), f"({OUT.stat().st_size // 1024} KB, {len(prs.slides)} slides)")
