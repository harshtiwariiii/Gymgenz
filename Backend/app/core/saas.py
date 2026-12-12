"""SaaS subscription tiers, priced for small-city gyms in India.

Competitors charge about Rs 299 to Rs 809 a month (checked 2026-12-09), so the
paid tiers sit at the low end and the free tier lets a gym try it with no risk.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Tier:
    code: str
    name: str
    price_inr_per_month: int
    member_limit: int | None
    features: tuple[str, ...]


TIERS: dict[str, Tier] = {
    "free": Tier("free", "Starter", 0, 50, ("members", "attendance", "payments", "nutrition", "strength")),
    "basic": Tier("basic", "Basic", 299, 300, ("members", "attendance", "payments", "nutrition", "strength", "whatsapp_reminders", "upi_links")),
    "pro": Tier("pro", "Pro", 599, None, ("members", "attendance", "payments", "nutrition", "strength", "whatsapp_reminders", "upi_links", "reports_export", "multi_staff")),
}

SUPPORTED_LANGUAGES = ("en", "hi")
