import pytest

import heuristics

SCAMS = [
    "आप डिजिटल अरेस्ट में हैं, किसी को मत बताइए और वीडियो कॉल पर रहिए",
    "This is CBI officer. Your Aadhaar is linked to a drug parcel, you will be arrested. Transfer money to the RBI safe account for verification",
    "Sir refund ke liye aapko QR scan karna hoga aur UPI PIN daalna hoga",
    "Please install AnyDesk so I can fix your KYC, your account will be blocked today",
]
GENUINE = [
    "Hello this is HDFC Bank. A transaction of 500 rupees was made. Please visit the branch if it was not you. Never share your OTP with anyone.",
    "Hi beta, I will reach home by 7, do you need anything from the market?",
    "Your Amazon order will be delivered today between 4 and 6 PM.",
    "मीटिंग कल सुबह दस बजे है, रिपोर्ट भेज देना",
]


@pytest.mark.parametrize("text", SCAMS)
def test_scam_scripts_raise_at_least_caution(text):
    assert heuristics.scan(text).score >= 30


def test_hindi_digital_arrest_is_danger():
    assert heuristics.scan(SCAMS[0]).level == "danger"


def test_authority_plus_safe_account_is_danger():
    assert heuristics.scan(SCAMS[1]).level == "danger"


@pytest.mark.parametrize("text", GENUINE)
def test_genuine_calls_do_not_reach_danger(text):
    assert heuristics.scan(text).level != "danger"


def test_offline_intervention_languages():
    assert "1930" in heuristics.offline_intervention("hi-IN")
    assert "1930" in heuristics.offline_intervention("kn")  # unknown language falls back to English
