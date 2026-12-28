import os
from functools import lru_cache

DEFAULT_DEV_SECRET = "dev-secret-change-me"
DEFAULT_DEMO_PASSWORD = "password123"
LOCAL_ENVS = {"dev", "test"}


def _bool(name: str, default: bool) -> bool:
    """Empty counts as not set: docker compose passes "" for a name missing from .env."""
    value = os.getenv(name, "").strip().lower()
    return value == "true" if value else default


class Settings:
    """Settings come only from environment variables (12-factor).

    APP_ENV is one of dev, test, prod. Outside dev and test the app refuses to
    start with the default JWT secret or with the demo data switched on, so a
    forgotten setting can't reach production.
    """

    def __init__(self) -> None:
        self.app_name = "GymFlow API"
        self.api_version = "0.3.0"
        self.api_prefix = "/api/v1"
        self.app_env = os.getenv("APP_ENV", "dev")
        self.database_url = os.getenv("DATABASE_URL", "sqlite:///./gymflow.db")
        self.jwt_secret_key = os.getenv("JWT_SECRET_KEY", DEFAULT_DEV_SECRET)
        self.jwt_algorithm = "HS256"
        self.access_token_expire_minutes = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
        self.refresh_token_expire_days = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
        # OWASP (2023+) recommends 600,000 PBKDF2-SHA256 iterations. Tests lower it for speed.
        self.password_hash_iterations = int(os.getenv("PASSWORD_HASH_ITERATIONS", "600000"))
        # Failed logins in LOGIN_WINDOW_SECONDS before a 429: per IP + email, per email (any IP), per IP (any email).
        self.login_max_attempts = int(os.getenv("LOGIN_MAX_ATTEMPTS", "5"))
        self.login_max_per_email = int(os.getenv("LOGIN_MAX_PER_EMAIL", "20"))
        self.login_max_per_ip = int(os.getenv("LOGIN_MAX_PER_IP", "50"))
        self.login_window_seconds = int(os.getenv("LOGIN_WINDOW_SECONDS", "900"))
        self.cors_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",") if o.strip()]
        self.default_timezone = os.getenv("DEFAULT_TIMEZONE", "Asia/Kolkata")
        self.seed_demo = _bool("SEED_DEMO", self.app_env in LOCAL_ENVS)
        self.demo_password = os.getenv("DEMO_PASSWORD", DEFAULT_DEMO_PASSWORD)
        # First platform admin, created by `python -m app.seed` when no admin exists yet.
        self.bootstrap_admin_email = os.getenv("BOOTSTRAP_ADMIN_EMAIL", "").strip().lower()
        self.bootstrap_admin_password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD", "")
        # Browser sessions use httpOnly cookies. Secure (HTTPS-only) everywhere but local dev/test.
        self.cookie_secure = _bool("COOKIE_SECURE", self.app_env not in LOCAL_ENVS)
        self.cookie_domain = os.getenv("COOKIE_DOMAIN") or None
        # Pricing switch. False (the default while GymFlow is piloted with local gyms): every
        # gym gets every feature with no member or staff limits, and no plan or price is shown
        # or charged. True: the Starter/Basic/Pro tiers in core/saas.py apply.
        self.pricing_enabled = _bool("PRICING_ENABLED", False)
        # Gym owners can create their own gym from the website's sign-up page.
        self.self_signup_enabled = _bool("SELF_SIGNUP_ENABLED", True)
        self.signups_per_ip_per_hour = int(os.getenv("SIGNUPS_PER_IP_PER_HOUR", "3"))
        # Where gyms pay their GymFlow subscription (UPI, zero fees). Empty = pay links hidden.
        self.platform_upi_id = os.getenv("PLATFORM_UPI_ID", "")
        self.platform_name = os.getenv("PLATFORM_NAME", "GymFlow")
        # Public web app address, used in password-reset emails.
        self.app_base_url = os.getenv("APP_BASE_URL", "http://localhost:3000").rstrip("/")
        # Email for password resets. Empty SMTP_HOST = no email is sent (the request still answers 202).
        self.smtp_host = os.getenv("SMTP_HOST", "")
        self.smtp_port = int(os.getenv("SMTP_PORT", "587"))
        self.smtp_user = os.getenv("SMTP_USER", "")
        self.smtp_password = os.getenv("SMTP_PASSWORD", "")
        self.smtp_from = os.getenv("SMTP_FROM", "GymFlow <no-reply@localhost>")
        self.smtp_starttls = _bool("SMTP_STARTTLS", True)
        self.password_reset_minutes = int(os.getenv("PASSWORD_RESET_MINUTES", "30"))
        # Mobile apps ask /meta on start: below MIN_APP_VERSION they must update.
        self.min_app_version = os.getenv("MIN_APP_VERSION", "1.0.0")
        self.latest_app_version = os.getenv("LATEST_APP_VERSION", "1.0.0")

    @property
    def is_local(self) -> bool:
        return self.app_env in LOCAL_ENVS

    def validate(self) -> None:
        if self.is_local:
            return
        if self.jwt_secret_key == DEFAULT_DEV_SECRET or len(self.jwt_secret_key) < 32:
            raise RuntimeError("JWT_SECRET_KEY must be set to a random value of 32+ characters outside dev/test")
        if not self.cookie_secure:
            raise RuntimeError("COOKIE_SECURE=false is only for local dev: over plain http a login can be stolen. Leave it empty and serve GymFlow over https")
        if self.seed_demo:
            raise RuntimeError("SEED_DEMO must be false outside dev/test: the demo logins have a published password")
        if self.bootstrap_admin_password and len(self.bootstrap_admin_password) < 12:
            raise RuntimeError("BOOTSTRAP_ADMIN_PASSWORD must be 12+ characters")


@lru_cache
def get_settings() -> Settings:
    return Settings()
