# ADR 0002: WhatsApp click-to-chat and UPI deep links before paid APIs

**Status:** accepted, 2026-12-12

**Context.** Small-city gyms are price-sensitive (competitors charge about ₹299–809 a month). The WhatsApp Business API and payment gateways need business verification, per-message or per-payment fees, and webhooks. Owners already use WhatsApp and UPI every day.

**Decision.** Reminders are stored as notifications. When the member consented, the API returns a `https://wa.me/<number>?text=<message>` link; the desk taps it, WhatsApp opens with the text typed, and they mark it sent. Payments use `upi://pay?pa=<gym upi id>&am=<amount>&cu=INR` links that open any UPI app with the amount filled in. Money goes straight to the gym; staff record it with the UPI reference, which is unique within the gym, so it can't be recorded twice.

**Consequences.** No fees and no onboarding delay. Sending is one tap per reminder, not automatic, and payments are confirmed by staff, not by a webhook. The notification rows already hold channel, status and a dedupe key, so a WhatsApp API provider and Razorpay (with signed, idempotent webhooks) can replace the links later without changing the data model.
