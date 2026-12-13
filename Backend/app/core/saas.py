"""SaaS subscription tiers, priced for small-city gyms in India.

Competitors charge about Rs 299 to Rs 809 a month (checked 2026-12-09), so the
paid tiers sit at the low end and the free tier lets a gym try it with no risk.

Limits are enforced on the server:
* member_limit: adding a member past it returns 402.
* staff_limit: staff logins besides the owner (receptionists and trainers).
* features: paid-only endpoints call require_feature(), which returns 402.
A paid tier whose subscription_valid_until has passed counts as the free tier.

While PRICING_ENABLED is false (the pilot with local gyms), every gym is on PILOT:
every feature, no limits, nothing to pay. The stored tier is kept, so switching
pricing on later puts each gym back on the tier it had.
"""

from dataclasses import dataclass
from datetime import date

from app.core.config import get_settings
from app.core.timeutils import gym_today

CORE = ("members", "attendance", "payments", "nutrition", "strength")
PAID = ("whatsapp_reminders", "upi_links", "reports_export")


@dataclass(frozen=True)
class Tier:
    code: str
    name: str
    price_inr_per_month: int
    member_limit: int | None
    staff_limit: int | None
    features: tuple[str, ...]


TIERS: dict[str, Tier] = {
    "free": Tier("free", "Starter", 0, 50, 1, CORE),
    "basic": Tier("basic", "Basic", 299, 300, 3, CORE + ("whatsapp_reminders", "upi_links")),
    "pro": Tier("pro", "Pro", 599, None, None, CORE + PAID),
}

PILOT = Tier("pilot", "Pilot", 0, None, None, CORE + PAID)

FEATURE_NAMES = {
    "whatsapp_reminders": "WhatsApp reminders",
    "upi_links": "UPI payment links",
    "reports_export": "CSV export",
}

SUPPORTED_LANGUAGES = ("en", "hi")


def pricing_enabled() -> bool:
    return get_settings().pricing_enabled


def effective_tier(gym, today: date) -> Tier:
    """The tier the gym can use today: a lapsed paid tier falls back to Starter.
    With pricing switched off every gym gets PILOT (everything, no limits)."""
    if not pricing_enabled():
        return PILOT
    tier = TIERS.get(gym.subscription_tier, TIERS["free"])
    if tier.code != "free" and gym.subscription_valid_until is not None and gym.subscription_valid_until < today:
        return TIERS["free"]
    return tier


def cheapest_tier_with(feature: str) -> Tier:
    return next(t for t in TIERS.values() if feature in t.features)


def has_feature(gym, feature: str) -> bool:
    return feature in effective_tier(gym, gym_today(gym.timezone)).features
