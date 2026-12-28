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
from datetime import date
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

RENEWAL_TODAY_TEMPLATES = {
    "en": "Hi {name}, your {plan} membership at {gym} ends today, {date}. Renew at the desk or pay by UPI to keep training.",
    "hi": "नमस्ते {name}, {gym} में आपकी {plan} सदस्यता आज, {date} को समाप्त हो रही है। ट्रेनिंग जारी रखने के लिए डेस्क पर या UPI से रिन्यू करें।",
}

DUES_TEMPLATES = {
    "en": "Hi {name}, Rs {due} is still due at {gym} for {what}. You can pay at the desk or by UPI. If you already paid, please tell us.",
    "hi": "नमस्ते {name}, {gym} में {what} के ₹{due} बाकी हैं। डेस्क पर या UPI से दे सकते हैं। अगर दे चुके हैं तो हमें बता दें।",
}

ENDED_TEMPLATES = {
    "en": "Hi {name}, your plan at {gym} ended on {date}. Renew at the desk or by UPI and keep your progress going.",
    "hi": "नमस्ते {name}, {gym} में आपका प्लान {date} को खत्म हो गया। डेस्क पर या UPI से रिन्यू करें और ट्रेनिंग जारी रखें।",
}

MISSING_TEMPLATES = {
    "en": "Hi {name}, we haven't seen you at {gym} since {date}. Is everything okay? Come in this week and we'll help you start again.",
    "hi": "नमस्ते {name}, {date} के बाद आप {gym} नहीं आए। सब ठीक है? इस हफ्ते आ जाइए, हम फिर से शुरू कराने में मदद करेंगे।",
}


def renewal_text(gym, name: str, plan: str, ends: date, today: date) -> str:
    days = (ends - today).days
    templates = RENEWAL_TEMPLATES if days > 0 else RENEWAL_TODAY_TEMPLATES
    return templates.get(gym.language, templates["en"]).format(gym=gym.name, name=name, plan=plan, date=ends.strftime("%d %b %Y"), days=days, s="" if days == 1 else "s")


RECEIPT_WORDS = {
    "en": {"title": "Receipt from {gym}", "paid": "{name} paid Rs {paid} on {date} ({method}).", "ref": "Reference: {reference}", "bill": "Bill: {invoice}, {what}",
           "left": "Still due: Rs {due}", "clear": "Nothing is due on this bill.", "cash": "cash", "upi": "UPI", "card": "card", "bank": "bank transfer"},
    "hi": {"title": "{gym} की रसीद", "paid": "{name} ने {date} को ₹{paid} दिए ({method})।", "ref": "रेफरेंस: {reference}", "bill": "बिल: {invoice}, {what}",
           "left": "अभी बाकी: ₹{due}", "clear": "इस बिल पर कुछ बाकी नहीं है।", "cash": "कैश", "upi": "UPI", "card": "कार्ड", "bank": "बैंक ट्रांसफर"},
}


def rupees(amount) -> str:
    """1499.00 reads as 1,499; paise show only when there are some."""
    value = Decimal(amount)
    return f"{value:,.0f}" if value == value.to_integral_value() else f"{value:,.2f}"


def receipt_text(payment, gym) -> str:
    """The receipt for one payment, ready to send on WhatsApp."""
    words = RECEIPT_WORDS.get(gym.language, RECEIPT_WORDS["en"])
    invoice = payment.invoice
    due = Decimal(invoice.due_amount if invoice else payment.due_amount)
    lines = [
        words["title"].format(gym=gym.name),
        words["paid"].format(name=payment.member.name, paid=rupees(payment.paid_amount), date=payment.payment_date.strftime("%d %b %Y"),
                             method=words.get(payment.payment_method, payment.payment_method)),
    ]
    if payment.reference:
        lines.append(words["ref"].format(reference=payment.reference))
    if invoice:
        lines.append(words["bill"].format(invoice=invoice.invoice_number, what=invoice.description or "membership"))
    if due > 0:
        lines.append(words["left"].format(due=rupees(due)))
    elif invoice:
        lines.append(words["clear"])
    return "\n".join(lines)
