# 60-second demo run-sheet

Before going on stage: open the live URL on your laptop AND `<URL>/guardian/?code=<your code>` on your phone (tap "Start watching", volume up). Pick Chrome. Keep a phone hotspot ready.

| Sec | Say | Do |
|----|-----|----|
| 0-8 | "Every year Indians lose ₹22,846 crore to cyber fraud. The scam is won during the call - and nothing helps the victim in that moment." | Show the app, point at the empty gauge |
| 8-20 | "This is a real-style 'digital arrest' call in Hindi." | Select **Digital arrest (Hindi)** -> **Play demo call** (caller voice on) |
| 20-35 | "Kavach is listening. Watch the meter... it just interrupted - in Hindi, in a calm voice." | Point at the red banner, the highlighted words in the transcript, "Warned X s after the sentence" |
| 35-45 | "Gemini fact-checked the claim with Google Search, and my guardian's phone is ringing right now." | Show the Search-grounded card, hold up the phone |
| 45-55 | "And Kavach already wrote the complaint for 1930." | **Draft 1930 complaint** -> **Generate** (have name typed beforehand) -> show it |
| 55-60 | "Tested on scripted calls: <X>% scams caught, <Y>% false alarms." | Scroll to "Measured results" |

If asked "what about genuine calls?" -> choose **Genuine bank call** and play it: the meter stays green.
If asked "is it Gemini or hardcoded?" -> open `/api/selftest`, show the model name in the header chip, then paste a NEW scam message in "Check a message" and get a live answer.
Backup: record a clean run at ~3:30 PM.
