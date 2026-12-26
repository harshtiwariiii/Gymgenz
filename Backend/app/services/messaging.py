"""Zero-cost channels that work for small-city gyms today.

* WhatsApp click-to-chat links (wa.me): the front desk taps one link per reminder
  and WhatsApp opens with the message typed. No WhatsApp Business API account
  or per-message fee is needed. An API provider can replace this later behind
  the same notification rows (channel = "whatsapp", status = sent/failed).
* UPI deep links (upi://pay): any UPI app (GPay, PhonePe, Paytm, BHIM) opens
  with the gym's UPI id and the amount filled in. Money goes straight to the gym;
  staff record it as a payment with the UPI reference.
"""

import re
from decimal import Decimal
from urllib.parse import quote, urlencode


def normalize_indian_mobile(mobile: str | None) -> str | None:
    if not mobile:
        return None
    digits = re.sub(r"\D", "", mobile)
    if len(digits) == 10:
        return "91" + digits
    if len(digits) == 11 and digits.startswith("0"):
        return "91" + digits[1:]
    if len(digits) == 12 and digits.startswith("91"):
        return digits
    return digits if len(digits) >= 10 else None


def whatsapp_link(mobile: str | None, message: str) -> str | None:
    number = normalize_indian_mobile(mobile)
    if not number:
        return None
    return f"https://wa.me/{number}?text={quote(message)}"


def upi_uri(upi_id: str, payee_name: str, amount: Decimal, note: str) -> str:
    params = {"pa": upi_id, "pn": payee_name, "am": f"{Decimal(amount):.2f}", "cu": "INR", "tn": note[:50]}
    return "upi://pay?" + urlencode(params, quote_via=quote)


RENEWAL_TEMPLATES = {
    "en": "Hi {name}, your {plan} membership at {gym} ends on {date} ({days} day{s} left). Renew at the desk or pay by UPI to keep training.",
    "hi": "नमस्ते {name}, {gym} में आपकी {plan} सदस्यता {date} को समाप्त हो रही है ({days} दिन बाकी)। ट्रेनिंग जारी रखने के लिए डेस्क पर या UPI से रिन्यू करें।",
}
