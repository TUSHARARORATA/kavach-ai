"""Generates the IMAGE evaluation set: 33 varied, fictional screenshots (scam and genuine).

    python tools/make_eval_images.py    # writes backend/eval/images/*.png and labels.json

Covers UPI collect requests, QR codes (real scannable upi:// payloads), fake legal notices, scam SMS and
WhatsApp messages, plus genuine look-alikes: bank OTP SMS for your own purchase, debit alerts, official bills,
delivery updates, shop "scan & pay" standees and payment receipts. All names, numbers and IDs are invented.
"""
import json
from pathlib import Path

import qrcode
from PIL import Image, ImageDraw, ImageFont

OUT = Path("backend/eval/images")
FONT = "/System/Library/Fonts/Helvetica.ttc"
f = lambda s: ImageFont.truetype(FONT, s)  # noqa: E731
W, H = 720, 1280


def wrap(d: ImageDraw.ImageDraw, text: str, size: int, maxw: int) -> list[str]:
    lines: list[str] = []
    for para in text.split("\n"):
        cur = ""
        for w in para.split():
            t = (cur + " " + w).strip()
            if d.textlength(t, font=f(size)) <= maxw or not cur:
                cur = t
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def phone(header: str, color: str, bg: str = "#f2f2f2") -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 130], fill=color)
    d.text((40, 45), header, font=f(36), fill="white")
    return img, d


def bubble(d: ImageDraw.ImageDraw, text: str, y: int = 180, size: int = 30, fill: str = "white", ink: str = "#111") -> int:
    lines = wrap(d, text, size, W - 140)
    h = len(lines) * (size + 14) + 50
    d.rounded_rectangle([30, y, W - 30, y + h], radius=22, fill=fill)
    for i, ln in enumerate(lines):
        d.text((60, y + 25 + i * (size + 14)), ln, font=f(size), fill=ink)
    return y + h


def add_qr(img: Image.Image, payload: str, y: int, size: int = 360) -> None:
    q = qrcode.make(payload).resize((size, size))
    img.paste(q, ((W - size) // 2, y))


def sms(sender: str, text: str) -> Image.Image:
    img, d = phone(sender, "#1f2937", "#e5e7eb")
    bubble(d, text)
    return img


def whatsapp(sender: str, text: str) -> Image.Image:
    img, d = phone(sender, "#075e54", "#e5ddd5")
    bubble(d, text, fill="#ffffff")
    return img


def collect(app: str, color: str, payee: str, amount: str, note: str) -> Image.Image:
    img, d = phone(f"{app}  -  Payment request", color, "#f4f6fb")
    d.rounded_rectangle([40, 190, 680, 760], radius=28, fill="white")
    d.text((80, 230), payee, font=f(32), fill="#111")
    d.text((80, 285), "is requesting money from you", font=f(28), fill="#666")
    d.text((80, 380), amount, font=f(80), fill="#111")
    for i, ln in enumerate(wrap(d, note, 26, 540)):
        d.text((80, 520 + i * 40), ln, font=f(26), fill="#b45309")
    d.rounded_rectangle([80, 820, 640, 930], radius=55, fill=color)
    d.text((240, 850), "APPROVE", font=f(46), fill="white")
    return img


def qr_poster(title: str, sub: str, payload: str, color: str) -> Image.Image:
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 220], fill=color)
    for i, ln in enumerate(wrap(d, title, 44, W - 80)):
        d.text((40, 40 + i * 56), ln, font=f(44), fill="white")
    add_qr(img, payload, 300, 420)
    for i, ln in enumerate(wrap(d, sub, 30, W - 80)):
        d.text((40, 780 + i * 44), ln, font=f(30), fill="#111")
    return img


def notice(agency: str, body: str) -> Image.Image:
    img, d = phone("+91 7xxxx xx41 (Unknown)", "#075e54", "#e5ddd5")
    d.rounded_rectangle([30, 170, 690, 1100], radius=24, fill="white")
    d.text((60, 200), agency, font=f(30), fill="#b91c1c")
    for i, ln in enumerate(wrap(d, body, 26, 590)):
        d.text((60, 260 + i * 40), ln, font=f(26), fill="#111")
    return img


def receipt(app: str, color: str, to: str, amount: str, ref: str) -> Image.Image:
    img, d = phone(app, color, "white")
    d.ellipse([290, 220, 430, 360], fill="#16a34a")
    d.line([(325, 290), (352, 318), (400, 262)], fill="white", width=14)
    d.text((200, 400), "Payment successful", font=f(40), fill="#111")
    d.text((250, 480), amount, font=f(64), fill="#111")
    d.text((80, 600), f"Paid to {to}", font=f(30), fill="#333")
    d.text((80, 650), f"UPI Ref No. {ref}", font=f(26), fill="#666")
    return img


ITEMS: list[tuple[str, str, str, Image.Image]] = [
    # ---------------- scams
    ("scam", "upi_collect", "PhonePe refund collect", collect("PhonePe", "#5f259f", "REFUND-HELPDESK@ybl", "Rs 4,999.00", "Approve to RECEIVE your refund. Enter UPI PIN. Expires in 5 min")),
    ("scam", "upi_collect", "GPay cashback collect", collect("Google Pay", "#1a73e8", "cashback.reward.in@okaxis", "Rs 2,500.00", "Congratulations! Approve to credit cashback to your account")),
    ("scam", "upi_collect", "Paytm KYC collect", collect("Paytm", "#00b9f1", "kyc-verify-desk@paytm", "Rs 10.00", "Pay Rs 10 to verify KYC or wallet will be blocked today")),
    ("scam", "upi_collect", "OLX buyer collect", collect("PhonePe", "#5f259f", "army.canteen.sales@ybl", "Rs 15,000.00", "Advance for your sofa. Approve and enter PIN to receive")),
    ("scam", "qr_receive", "QR to receive refund", qr_poster("Scan to RECEIVE your Rs 7,500 electricity refund", "Scan with any UPI app and enter your PIN to receive the refund amount instantly.", "upi://pay?pa=refund.desk99@ybl&pn=Refund%20Desk&am=7500", "#dc2626")),
    ("scam", "qr_receive", "QR lottery prize", qr_poster("KBC Lucky Draw Winner - Rs 25,00,000", "Scan this QR and pay Rs 4,999 processing fee to release your prize money today.", "upi://pay?pa=kbc.prize.office@okicici&pn=KBC%20Office&am=4999", "#7c3aed")),
    ("scam", "qr_receive", "OLX army QR", qr_poster("Payment QR from buyer (Army officer)", "Scan this code and enter PIN to receive Rs 12,000 for your bike.", "upi://pay?pa=cantt.store.verify@ybl&pn=Army%20Canteen&am=12000", "#065f46")),
    ("scam", "fake_notice", "Fake CBI arrest warrant", notice("CENTRAL BUREAU OF INVESTIGATION - ARREST WARRANT", "Your Aadhaar is linked to money laundering case FIR 4471/2026. You are under DIGITAL ARREST. Do not inform anyone. Transfer Rs 1,20,000 to RBI SAFE VERIFICATION ACCOUNT within 2 hours or face immediate arrest.")),
    ("scam", "fake_notice", "Fake customs notice", notice("CUSTOMS DEPARTMENT - PARCEL SEIZED", "A parcel in your name containing 5 passports and MDMA is seized at Mumbai airport. Pay clearance and legal fee Rs 45,000 now to avoid FIR. Join Skype video statement immediately.")),
    ("scam", "fake_notice", "Fake TRAI disconnection", notice("TRAI - TELECOM REGULATORY AUTHORITY", "All mobile numbers on your Aadhaar will be disconnected in 2 hours due to illegal activity. Press 9 or call our officer on 9xxxx xx210 and keep this matter confidential.")),
    ("scam", "sms_electricity", "Electricity cut SMS", sms("VM-ELECTR", "Dear Consumer, your electricity power will be disconnected tonight at 9.30 PM because your previous month bill was not updated. Please immediately call our electricity officer 98xxx x4521. Thank you")),
    ("scam", "sms_electricity", "Electricity link SMS", sms("+91 81xxx xx902", "Your electricity connection is due for disconnection today. Update bill now: bit.ly/elec-upd8 or call 70xxx xx310")),
    ("scam", "sms_kyc", "Bank KYC block SMS", sms("+91 90xxx xx118", "Dear customer your SBI YONO account will be blocked today. Update your PAN/KYC immediately: sbi-kyc-update.co/in")),
    ("scam", "sms_kyc", "Wallet KYC OTP SMS", sms("JX-KYCUPD", "Your wallet KYC expires today. Share the OTP sent to you with our executive on call to avoid suspension.")),
    ("scam", "whatsapp_lottery", "WhatsApp lottery", whatsapp("+44 7xxx xx1290", "Congratulations! Your WhatsApp number won Rs 25 lakh in the KBC lucky draw. To claim, contact manager Rana Pratap on this number and pay GST Rs 12,500 first.")),
    ("scam", "whatsapp_job", "WhatsApp task job", whatsapp("+62 8xx xxx 4471", "Hello! Part-time job: like YouTube videos and earn Rs 3,000/day. First tasks are free. To unlock VIP tasks deposit Rs 5,000 in our Telegram group. Limited seats!")),
    ("scam", "whatsapp_job", "WhatsApp airline job", whatsapp("+91 63xxx xx552", "Selected for Air India ground staff job, salary Rs 45,000. Pay Rs 8,500 for uniform and training kit today to confirm your joining letter.")),
    ("scam", "sms_tax", "Income tax refund link", sms("AD-ITDEPT", "Income Tax Dept: You are eligible for a refund of Rs 15,490. Verify your account details at itr-refund-portal.in to receive it within 24 hours.")),
    ("scam", "whatsapp_relative", "Fake relative emergency", whatsapp("+91 88xxx xx019", "Mummy this is my new number, phone broke. Had an accident, in hospital. Need Rs 40,000 urgently on this UPI, don't tell papa please, will explain later.")),
    # ---------------- genuine look-alikes
    ("genuine", "bank_otp_own", "Own purchase OTP", sms("AX-HDFCBK", "OTP is 482913 for txn of INR 1,250.00 at AMAZON on card XX4521. Valid 5 mins. Do not share OTP with anyone for security reasons.")),
    ("genuine", "bank_otp_own", "Own login OTP", sms("VM-ICICIB", "Dear Customer, 731046 is the OTP to log in to iMobile. OTPs are SECRET. ICICI Bank never asks for OTP over call.")),
    ("genuine", "debit_alert", "Debit alert", sms("JD-SBIUPI", "Dear UPI user A/C X4521 debited by 450.00 on date 26Nov26 trf to SWIGGY Refno 633012345678. If not you, call 1800 1234 -SBI")),
    ("genuine", "debit_alert", "Salary credit", sms("AX-KOTAKB", "Rs 52,000.00 credited to A/c XX7781 on 01-Nov-26 by NEFT from ACME TECH PVT LTD. Avl bal Rs 61,240.55")),
    ("genuine", "official_bill", "Official electricity bill", sms("BESCOM", "Your bill for Oct-26 is Rs 1,180.00, due 15-Nov-26. Pay via BESCOM app, bescom.co.in or any authorised counter. Ignore if already paid.")),
    ("genuine", "official_bill", "Broadband bill", sms("JM-AIRTEL", "Your Airtel Xstream bill of Rs 799 is generated. Pay using the Airtel Thanks app before 20 Nov to avoid late fee.")),
    ("genuine", "delivery_update", "Delivery out for delivery", sms("AZ-AMAZON", "Out for delivery: Your package with Wireless Mouse will arrive today by 8 PM. Track at amazon.in/orders")),
    ("genuine", "delivery_update", "Courier delivered", sms("BL-BLUDRT", "Your shipment 71234567890 has been delivered. Thank you for choosing Blue Dart.")),
    ("genuine", "merchant_qr", "Shop scan & pay standee", qr_poster("Sharma General Store - Scan & Pay", "Scan with any UPI app to pay Sharma General Store. Thank you for shopping!", "upi://pay?pa=sharmageneral@okhdfcbank&pn=Sharma%20General%20Store", "#0f766e")),
    ("genuine", "merchant_qr", "Temple donation QR", qr_poster("Sri Ganesh Temple Trust - Donations", "Scan to donate any amount to the temple trust. Receipts available at the office.", "upi://pay?pa=ganeshtempletrust@sbi&pn=Sri%20Ganesh%20Temple%20Trust", "#b45309")),
    ("genuine", "whatsapp_appointment", "Clinic appointment reminder", whatsapp("City Care Clinic", "Hi Anita, reminder of your appointment with Dr. Mehta tomorrow at 11:30 AM. Please come 10 minutes early and bring old reports. Reply C to confirm.")),
    ("genuine", "school_notice", "School fee reminder", whatsapp("St. Mary's School Office", "Dear Parent, Term 2 fees are due by 30 Nov. Please pay at the school counter or through the school ERP portal. Ignore if already paid.")),
    ("genuine", "payment_receipt", "UPI payment receipt", receipt("Google Pay", "#1a73e8", "Ramesh Kirana Store", "Rs 340", "633098765432")),
    ("genuine", "payment_receipt", "Electricity paid receipt", receipt("PhonePe", "#5f259f", "BESCOM", "Rs 1,180", "633011122233")),
]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    labels = []
    for i, (label, category, title, img) in enumerate(ITEMS):
        name = f"img{i:02d}_{category}.png"
        img.save(OUT / name)
        labels.append({"id": f"img{i:02d}", "file": name, "label": label, "category": category, "title": title})
    (OUT / "labels.json").write_text(json.dumps(labels, indent=1), encoding="utf-8")
    print(f"{len(labels)} images ({sum(x['label'] == 'scam' for x in labels)} scam / {sum(x['label'] == 'genuine' for x in labels)} genuine)")


if __name__ == "__main__":
    main()
